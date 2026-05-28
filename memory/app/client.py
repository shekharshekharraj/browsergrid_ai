import logging
import os
from urllib.parse import urlparse

import weaviate
from weaviate.classes.config import Configure, DataType, Property

LOGGER = logging.getLogger("browsergrid.memory.client")

WEAVIATE_URL = os.getenv("WEAVIATE_URL", "http://weaviate:8080")
WORKFLOW_MEMORY_COLLECTION = "WorkflowMemory"
PAGE_KNOWLEDGE_COLLECTION = "PageKnowledge"

_client: weaviate.WeaviateClient | None = None
_available = False


def _parse_weaviate_host() -> tuple[str, int]:
    parsed = urlparse(WEAVIATE_URL)
    host = parsed.hostname or "weaviate"
    port = parsed.port or 8080
    return host, port


def get_client() -> weaviate.WeaviateClient | None:
    global _client, _available
    if _client is not None:
        return _client if _available else None
    try:
        host, port = _parse_weaviate_host()
        _client = weaviate.connect_to_local(host=host, port=port, grpc_port=50051)
        _client.is_ready()
        _available = True
        LOGGER.info("Connected to Weaviate at %s:%s", host, port)
    except Exception as exc:
        LOGGER.warning("Weaviate unavailable: %s", exc)
        _client = None
        _available = False
    return _client if _available else None


def is_available() -> bool:
    return get_client() is not None


def ensure_collections() -> None:
    client = get_client()
    if client is None:
        return

    existing = {name for name in client.collections.list_all()}
    if WORKFLOW_MEMORY_COLLECTION not in existing:
        client.collections.create(
            name=WORKFLOW_MEMORY_COLLECTION,
            vectorizer_config=Configure.Vectorizer.none(),
            properties=[
                Property(name="job_id", data_type=DataType.TEXT),
                Property(name="url", data_type=DataType.TEXT),
                Property(name="workflow_type", data_type=DataType.TEXT),
                Property(name="extracted_content", data_type=DataType.TEXT),
                Property(name="success", data_type=DataType.BOOL),
                Property(name="error_message", data_type=DataType.TEXT),
                Property(name="duration_seconds", data_type=DataType.NUMBER),
                Property(name="timestamp", data_type=DataType.DATE),
            ],
        )
    if PAGE_KNOWLEDGE_COLLECTION not in existing:
        client.collections.create(
            name=PAGE_KNOWLEDGE_COLLECTION,
            vectorizer_config=Configure.Vectorizer.none(),
            properties=[
                Property(name="url", data_type=DataType.TEXT),
                Property(name="domain", data_type=DataType.TEXT),
                Property(name="page_title", data_type=DataType.TEXT),
                Property(name="main_content", data_type=DataType.TEXT),
                Property(name="page_structure", data_type=DataType.TEXT),
                Property(name="last_visited", data_type=DataType.DATE),
                Property(name="visit_count", data_type=DataType.INT),
            ],
        )
