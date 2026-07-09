from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from pymongo import ASCENDING

from app.schemas.auth import UserDocument
from app.services.mongo import get_mongo_db


class UserStore:
    def __init__(self) -> None:
        self._fallback_lock = asyncio.Lock()
        self._fallback_users: dict[str, dict[str, Any]] = {}

    async def ensure_indexes(self) -> None:
        try:
            collection = get_mongo_db()["users"]
            await collection.create_index([("email", ASCENDING)], unique=True)
        except RuntimeError:
            # Local fallback keeps auth usable when Mongo is not configured.
            return

    async def get_by_email(self, email: str) -> UserDocument | None:
        normalized_email = email.strip().lower()
        try:
            collection = get_mongo_db()["users"]
            doc = await collection.find_one({"email": normalized_email})
            return self._parse_doc(doc)
        except RuntimeError:
            async with self._fallback_lock:
                doc = self._fallback_users.get(normalized_email)
                return self._parse_doc(doc)

    async def get_by_id(self, user_id: str) -> UserDocument | None:
        try:
            collection = get_mongo_db()["users"]
            if ObjectId.is_valid(user_id):
                doc = await collection.find_one({"_id": ObjectId(user_id)})
            else:
                doc = None
            return self._parse_doc(doc)
        except RuntimeError:
            async with self._fallback_lock:
                for item in self._fallback_users.values():
                    if item.get("_id") == user_id:
                        return self._parse_doc(item)
                return None

    async def create_user(self, name: str, email: str, password_hash: str, role: str = "admin") -> UserDocument:
        normalized_email = email.strip().lower()
        name_clean = name.strip()
        now = datetime.now(timezone.utc)

        try:
            collection = get_mongo_db()["users"]
            payload = {
                "name": name_clean,
                "email": normalized_email,
                "password_hash": password_hash,
                "role": role,
                "created_at": now,
                "updated_at": now,
            }
            result = await collection.insert_one(payload)
            saved = await collection.find_one({"_id": result.inserted_id})
            user = self._parse_doc(saved)
            if user is None:
                raise RuntimeError("Unable to load created user")
            return user
        except RuntimeError:
            async with self._fallback_lock:
                if normalized_email in self._fallback_users:
                    raise ValueError("Email already registered")
                user_id = str(ObjectId())
                doc = {
                    "_id": user_id,
                    "name": name_clean,
                    "email": normalized_email,
                    "password_hash": password_hash,
                    "role": role,
                    "created_at": now,
                    "updated_at": now,
                }
                self._fallback_users[normalized_email] = doc
                user = self._parse_doc(doc)
                if user is None:
                    raise RuntimeError("Unable to store fallback user")
                return user

    @staticmethod
    def _parse_doc(doc: Any) -> UserDocument | None:
        if not doc:
            return None
        serialized = dict(doc)
        if isinstance(serialized.get("_id"), ObjectId):
            serialized["_id"] = str(serialized["_id"])
        return UserDocument.model_validate(serialized)


user_store = UserStore()
