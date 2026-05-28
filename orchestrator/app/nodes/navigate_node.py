import logging
import time

from playwright.async_api import async_playwright

LOGGER = logging.getLogger("browsergrid.orchestrator.navigate")


def build_navigate_node(node_duration_histogram, checkpoint_counter):
    async def navigate_node(state: dict[str, str]) -> dict[str, str]:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        url = state.get("url", "")
        LOGGER.info("Job %s: navigate_node opening %s", job_id, url)

        if state.get("error"):
            LOGGER.info("Job %s: navigate_node skipped due to prior error", job_id)
            result = {"status": state.get("status", "failed")}
            node_duration_histogram.labels(node_name="navigate_node").observe(
                time.perf_counter() - started_at
            )
            checkpoint_counter.inc()
            return result

        try:
            async with async_playwright() as playwright:
                launch_started_at = time.perf_counter()
                browser = await playwright.chromium.launch(headless=True)
                launch_duration_seconds = time.perf_counter() - launch_started_at
                try:
                    page = await browser.new_page()
                    await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                    html = await page.content()
                finally:
                    await browser.close()

            result = {
                "status": "navigated",
                "page_content": html,
                "browser_launch_duration_seconds": launch_duration_seconds,
                "error": "",
            }
        except Exception as exc:
            LOGGER.exception("Job %s: navigate_node failed", job_id)
            result = {
                "status": "failed",
                "page_title": "",
                "page_content": "",
                "browser_launch_duration_seconds": 0.0,
                "error": f"navigate_node failed: {exc}",
            }

        node_duration_histogram.labels(node_name="navigate_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return navigate_node
