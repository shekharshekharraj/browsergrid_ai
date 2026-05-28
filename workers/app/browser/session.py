import logging
import os
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from motor.motor_asyncio import AsyncIOMotorClient

LOGGER = logging.getLogger("browsergrid.worker.browser.session")

MONGO_URL = os.getenv("MONGO_URL")
MONGO_DB = os.getenv("MONGO_DB", "browsergrid_logs")
SESSION_COLLECTION = os.getenv("BROWSER_SESSION_COLLECTION", "browser_sessions")

_client: AsyncIOMotorClient | None = None


def _get_collection():
    global _client
    if not MONGO_URL:
        return None
    if _client is None:
        import certifi

        _client = AsyncIOMotorClient(MONGO_URL, tlsCAFile=certifi.where())
    return _client[MONGO_DB][SESSION_COLLECTION]


def _domain(url: str) -> str:
    return urlparse(url).netloc or url


async def save_session(domain: str, storage_state: dict[str, Any]) -> bool:
    collection = _get_collection()
    if collection is None:
        return False
    try:
        await collection.update_one(
            {"domain": domain},
            {
                "$set": {
                    "domain": domain,
                    "storage_state": storage_state,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
            upsert=True,
        )
        return True
    except Exception as exc:
        LOGGER.warning("save_session failed for %s: %s", domain, exc)
        return False


async def load_session(domain: str) -> dict[str, Any] | None:
    collection = _get_collection()
    if collection is None:
        return None
    try:
        document = await collection.find_one({"domain": domain})
        if not document:
            return None
        return document.get("storage_state")
    except Exception as exc:
        LOGGER.warning("load_session failed for %s: %s", domain, exc)
        return None


async def clear_session(domain: str) -> bool:
    collection = _get_collection()
    if collection is None:
        return False
    try:
        await collection.delete_one({"domain": domain})
        return True
    except Exception as exc:
        LOGGER.warning("clear_session failed for %s: %s", domain, exc)
        return False


async def load_session_for_url(url: str) -> dict[str, Any] | None:
    return await load_session(_domain(url))
