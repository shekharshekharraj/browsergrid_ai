from app.collections.page_knowledge import retrieve_page_knowledge
from app.collections.workflow_memory import retrieve_similar_workflows


def build_execution_context(url: str) -> dict:
    page = retrieve_page_knowledge(url)
    similar = retrieve_similar_workflows(url, limit=3)
    context_lines: list[str] = []
    if page:
        context_lines.append(
            f"Known page structure for {url}: {page.get('page_structure', '')[:500]}"
        )
    for workflow in similar:
        status = "succeeded" if workflow.get("success") else "failed"
        context_lines.append(
            f"Past workflow {workflow.get('job_id', '')} ({status}): "
            f"{workflow.get('extracted_content', '')[:200]}"
        )
    return {
        "page_knowledge": page,
        "similar_workflows": similar,
        "context_text": "\n".join(context_lines),
    }
