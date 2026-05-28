import logging
import time

from bs4 import BeautifulSoup

LOGGER = logging.getLogger("browsergrid.orchestrator.extract")


def build_extract_node(node_duration_histogram, checkpoint_counter):
    async def extract_node(state: dict[str, str]) -> dict[str, str]:
        started_at = time.perf_counter()
        job_id = state.get("job_id", "unknown")
        LOGGER.info("Job %s: extract_node extracting content", job_id)

        if state.get("error"):
            LOGGER.info("Job %s: extract_node skipped due to prior error", job_id)
            result = {"status": state.get("status", "failed")}
            node_duration_histogram.labels(node_name="extract_node").observe(
                time.perf_counter() - started_at
            )
            checkpoint_counter.inc()
            return result

        try:
            soup = BeautifulSoup(state.get("page_content", ""), "html.parser")
            title = soup.title.string.strip() if soup.title and soup.title.string else ""

            main_candidate = soup.find("main") or soup.find("article") or soup.body
            page_text = ""
            if main_candidate is not None:
                page_text = main_candidate.get_text(separator=" ", strip=True)

            result = {
                "status": "extracted",
                "page_title": title,
                "page_content": page_text,
                "error": "",
            }
        except Exception as exc:
            LOGGER.exception("Job %s: extract_node failed", job_id)
            result = {
                "status": "failed",
                "error": f"extract_node failed: {exc}",
            }

        node_duration_histogram.labels(node_name="extract_node").observe(
            time.perf_counter() - started_at
        )
        checkpoint_counter.inc()
        return result

    return extract_node
