import logging
from datetime import datetime, timezone
from urllib.parse import urlparse

from weaviate.classes.query import Filter

from app.client import PAGE_KNOWLEDGE_COLLECTION, get_client

LOGGER = logging.getLogger("browsergrid.memory.page")


def _domain(url: str) -> str:
    return urlparse(url).netloc or url


def store_page_knowledge(
    url: str,
    content: str,
    structure: str,
    page_title: str = "",
) -> bool:
    client = get_client()
    if client is None:
        return False

    domain = _domain(url)
    now = datetime.now(timezone.utc).isoformat()
    try:
        collection = client.collections.get(PAGE_KNOWLEDGE_COLLECTION)
        existing = collection.query.fetch_objects(
            filters=Filter.by_property("url").equal(url),
            limit=1,
        )
        if existing.objects:
            obj = existing.objects[0]
            visit_count = int((obj.properties or {}).get("visit_count", 0)) + 1
            collection.data.update(
                uuid=obj.uuid,
                properties={
                    "page_title": page_title,
                    "main_content": content[:8000],
                    "page_structure": structure[:4000],
                    "last_visited": now,
                    "visit_count": visit_count,
                },
            )
        else:
            collection.data.insert(
                properties={
                    "url": url,
                    "domain": domain,
                    "page_title": page_title,
                    "main_content": content[:8000],
                    "page_structure": structure[:4000],
                    "last_visited": now,
                    "visit_count": 1,
                }
            )
        return True
    except Exception as exc:
        LOGGER.warning("store_page_knowledge failed: %s", exc)
        return False


def retrieve_page_knowledge(url: str) -> dict | None:
    client = get_client()
    if client is None:
        return None

    try:
        collection = client.collections.get(PAGE_KNOWLEDGE_COLLECTION)
        response = collection.query.fetch_objects(
            filters=Filter.by_property("url").equal(url),
            limit=1,
        )
        if not response.objects:
            return None
        props = response.objects[0].properties or {}
        return {
            "url": props.get("url", ""),
            "domain": props.get("domain", ""),
            "page_title": props.get("page_title", ""),
            "main_content": props.get("main_content", ""),
            "page_structure": props.get("page_structure", ""),
            "last_visited": props.get("last_visited", ""),
            "visit_count": props.get("visit_count", 0),
        }
    except Exception as exc:
        LOGGER.warning("retrieve_page_knowledge failed: %s", exc)
        return None
