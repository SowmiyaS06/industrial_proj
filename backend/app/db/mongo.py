from functools import lru_cache
import logging

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import get_settings


logger = logging.getLogger(__name__)


@lru_cache
def get_mongo_client() -> MongoClient:
    settings = get_settings()
    return MongoClient(
        settings.mongo_uri,
        serverSelectionTimeoutMS=settings.mongo_connect_timeout_ms,
        uuidRepresentation="standard",
    )


def get_database() -> Database:
    settings = get_settings()
    return get_mongo_client()[settings.mongo_db_name]


@lru_cache
def _ensure_indexes() -> bool:
    try:
        collection = get_database()["documents"]
        collection.create_index("filename")
        collection.create_index("file_hash")
        collection.create_index("uploaded_at")

        queries = get_database()["queries"]
        queries.create_index("document_id")
        queries.create_index("asked_at")
    except Exception as exc:
        logger.exception("MongoDB index creation failed")
        raise RuntimeError("Failed to initialize MongoDB indexes.") from exc
    return True


def get_documents_collection() -> Collection:
    _ensure_indexes()
    return get_database()["documents"]


def get_queries_collection() -> Collection:
    _ensure_indexes()
    return get_database()["queries"]


def ping_mongo() -> bool:
    try:
        get_mongo_client().admin.command("ping")
    except Exception as exc:
        logger.exception("MongoDB ping failed")
        raise RuntimeError(
            "Unable to connect to MongoDB. Verify MONGO_URI and ensure MongoDB is running."
        ) from exc
    return True


def init_mongo() -> None:
    ping_mongo()
    _ensure_indexes()
