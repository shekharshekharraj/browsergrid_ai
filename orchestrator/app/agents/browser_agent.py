import json
import logging
import re
import time
from typing import Any

from playwright.async_api import async_playwright

from app.browser.session import load_session_for_url, save_session
from app.memory_client import store_page_memory
from app.services.ai_gateway import generate_text

LOGGER = logging.getLogger("browsergrid.orchestrator.browser_agent")

MAX_REACT_STEPS = 8


class BrowserToolContext:
    def __init__(self, url: str, job_id: str, memory_context: str, use_session: bool):
        self.url = url
        self.job_id = job_id
        self.memory_context = memory_context
        self.use_session = use_session
        self.page_title = ""
        self.page_content = ""
        self.page_structure = ""
        self.browser_launch_duration_seconds = 0.0
        self.observations: list[str] = []
        self._playwright = None
        self._browser = None
        self._page = None

    async def _ensure_browser(self) -> None:
        if self._page is not None:
            return
        self._playwright = await async_playwright().start()
        launch_started = time.perf_counter()
        self._browser = await self._playwright.chromium.launch(headless=True)
        self.browser_launch_duration_seconds = time.perf_counter() - launch_started
        context_kwargs: dict[str, Any] = {}
        if self.use_session:
            storage_state = await load_session_for_url(self.url)
            if storage_state:
                context_kwargs["storage_state"] = storage_state
        context = await self._browser.new_context(**context_kwargs)
        self._page = await context.new_page()

    async def close(self) -> None:
        if self._browser:
            if self.use_session:
                try:
                    storage_state = await self._page.context.storage_state()
                    from urllib.parse import urlparse

                    domain = urlparse(self.url).netloc
                    await save_session(domain, storage_state)
                except Exception:
                    LOGGER.warning("Failed to save browser session", exc_info=True)
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def navigate_tool(self, url: str | None = None) -> str:
        await self._ensure_browser()
        target = url or self.url
        await self._page.goto(target, wait_until="domcontentloaded", timeout=30000)
        html = await self._page.content()
        self.page_structure = _summarize_structure(html)
        return f"Navigated to {target}"

    async def click_tool(self, selector: str) -> str:
        await self._ensure_browser()
        await self._page.click(selector, timeout=10000)
        return f"Clicked {selector}"

    async def extract_tool(self, selector: str = "body") -> str:
        await self._ensure_browser()
        if selector == "body":
            text = await self._page.inner_text("body")
        else:
            text = await self._page.inner_text(selector)
        self.page_content = text[:8000]
        self.page_title = await self._page.title()
        return f"Extracted {len(self.page_content)} characters"

    async def screenshot_tool(self) -> str:
        await self._ensure_browser()
        path = f"/tmp/{self.job_id}.png"
        await self._page.screenshot(path=path)
        return f"Screenshot saved to {path}"

    async def scroll_tool(self, direction: str = "down") -> str:
        await self._ensure_browser()
        delta = 800 if direction.lower() == "down" else -800
        await self._page.mouse.wheel(0, delta)
        return f"Scrolled {direction}"

    async def type_tool(self, selector: str, text: str) -> str:
        await self._ensure_browser()
        await self._page.fill(selector, text)
        return f"Typed into {selector}"

    async def wait_tool(self, seconds: float = 1.0) -> str:
        await self._ensure_browser()
        await self._page.wait_for_timeout(int(seconds * 1000))
        return f"Waited {seconds}s"

    async def run_tool(self, action: str, action_input: dict[str, Any]) -> str:
        if action == "navigate_tool":
            return await self.navigate_tool(action_input.get("url"))
        if action == "click_tool":
            return await self.click_tool(action_input.get("selector", "body"))
        if action == "extract_tool":
            return await self.extract_tool(action_input.get("selector", "body"))
        if action == "screenshot_tool":
            return await self.screenshot_tool()
        if action == "scroll_tool":
            return await self.scroll_tool(action_input.get("direction", "down"))
        if action == "type_tool":
            return await self.type_tool(
                action_input.get("selector", "body"),
                action_input.get("text", ""),
            )
        if action == "wait_tool":
            return await self.wait_tool(float(action_input.get("seconds", 1)))
        if action == "finish":
            return "finish"
        return f"Unknown tool: {action}"


def _summarize_structure(html: str) -> str:
    tags = re.findall(r"<(h1|h2|h3|main|article|section|div)[^>]*>", html[:20000], re.I)
    unique = list(dict.fromkeys(tags))[:20]
    return ", ".join(unique) if unique else "generic-html-page"


def _parse_agent_response(text: str) -> dict[str, Any]:
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group())
    except json.JSONDecodeError:
        pass
    return {
        "thought": text[:300],
        "action": "extract_tool",
        "action_input": {"selector": "body"},
        "done": False,
    }


async def run_browser_agent(state: dict[str, Any]) -> dict[str, Any]:
    job_id = state.get("job_id", "")
    url = state.get("url", "")
    memory_context = state.get("memory_context", "")
    use_session = bool(state.get("use_session", False))
    page_knowledge = state.get("page_knowledge") or {}

    ctx = BrowserToolContext(url, job_id, memory_context, use_session)
    observations: list[str] = []
    done = False
    error = ""

    try:
        if page_knowledge:
            ctx.page_structure = str(page_knowledge.get("page_structure", ""))
            observations.append(
                f"Using cached page structure: {ctx.page_structure[:200]}"
            )
            await ctx.navigate_tool(url)
            await ctx.extract_tool("body")
            done = True
        else:
            for step in range(MAX_REACT_STEPS):
                prompt = (
                    "You are a browser ReAct agent. Goal: extract job listings content.\n"
                    f"URL: {url}\nMemory context:\n{memory_context}\n"
                    f"Observations:\n" + "\n".join(observations[-5:]) + "\n"
                    "Respond JSON only: "
                    '{"thought":"...","action":"navigate_tool|click_tool|extract_tool|'
                    'scroll_tool|type_tool|wait_tool|finish","action_input":{},"done":false}\n'
                )
                llm = await generate_text(
                    task_type="extraction",
                    prompt=prompt,
                    complexity="low",
                    job_id=job_id,
                    trace_name=f"browser_agent_step_{step}",
                )
                if llm.get("error") and not llm.get("text"):
                    raise RuntimeError(llm["error"])

                parsed = _parse_agent_response(llm.get("text", ""))
                thought = parsed.get("thought", "")
                action = parsed.get("action", "extract_tool")
                action_input = parsed.get("action_input", {}) or {}
                observations.append(f"Thought: {thought}")

                if action == "finish" or parsed.get("done"):
                    await ctx.extract_tool("body")
                    done = True
                    break

                observation = await ctx.run_tool(action, action_input)
                observations.append(f"Observation: {observation}")
                if action == "extract_tool" and len(ctx.page_content) > 100:
                    done = True
                    break

            if not done:
                await ctx.navigate_tool(url)
                await ctx.extract_tool("body")
                done = bool(ctx.page_content)

        if ctx.page_content:
            await store_page_memory(
                url,
                ctx.page_content,
                ctx.page_structure or _summarize_structure(""),
                ctx.page_title,
            )

        status = "extracted" if done and ctx.page_content else "failed"
        if not ctx.page_content:
            error = "browser_agent could not extract content"

        return {
            "status": status,
            "page_title": ctx.page_title,
            "page_content": ctx.page_content,
            "page_structure": ctx.page_structure,
            "browser_launch_duration_seconds": ctx.browser_launch_duration_seconds,
            "error": error,
            "agent_observations": "\n".join(observations[-10:]),
        }
    except Exception as exc:
        LOGGER.exception("browser_agent failed for job %s", job_id)
        return {
            "status": "failed",
            "error": f"browser_agent failed: {exc}",
            "page_title": "",
            "page_content": "",
            "browser_launch_duration_seconds": 0.0,
        }
    finally:
        await ctx.close()


async def run_legacy_fallback(state: dict[str, Any], legacy_nodes: dict) -> dict[str, Any]:
    navigate = legacy_nodes["navigate_node"]
    extract = legacy_nodes["extract_node"]
    result = await navigate(state)
    merged = {**state, **result}
    result = await extract(merged)
    return {**merged, **result}
