from __future__ import annotations

import logging

import certifi
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

logger = logging.getLogger(__name__)

mongo_client: AsyncIOMotorClient | None = None
mongo_db: AsyncIOMotorDatabase | None = None


async def connect_mongo() -> None:
    """Initialize a single shared MongoDB client for the app lifecycle."""
    global mongo_client, mongo_db
    if not settings.mongo_uri:
        return

    if mongo_client is not None:
        return

    try:
        mongo_client = AsyncIOMotorClient(settings.mongo_uri, tlsCAFile=certifi.where())
        mongo_db = mongo_client[settings.mongo_db_name]
        await mongo_db.command("ping")
        logger.info("Connected to MongoDB database '%s'", settings.mongo_db_name)
    except Exception:
        logger.exception("Failed to connect to MongoDB")
        mongo_client = None
        mongo_db = None


async def close_mongo() -> None:
    """Close MongoDB client when the app shuts down."""
    global mongo_client, mongo_db
    if mongo_client is not None:
        mongo_client.close()
    mongo_client = None
    mongo_db = None


def get_mongo_db() -> AsyncIOMotorDatabase:
    if mongo_db is None:
        raise RuntimeError("MongoDB is not connected. Set MONGO_URI and restart the API.")
    return mongo_db