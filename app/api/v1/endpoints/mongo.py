from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.mongo import get_mongo_db

router = APIRouter()


class AtlasDemoCreate(BaseModel):
    key: str = Field(min_length=1, max_length=120)
    value: Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    doc["id"] = str(doc.pop("_id"))
    return doc


@router.post("/demo")
async def create_demo_document(payload: AtlasDemoCreate) -> dict[str, Any]:
    try:
        db = get_mongo_db()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    doc = {
        "key": payload.key,
        "value": payload.value,
        "created_at": _now_iso(),
    }
    result = await db["atlas_demo"].insert_one(doc)
    saved = await db["atlas_demo"].find_one({"_id": result.inserted_id})
    if saved is None:
        raise HTTPException(status_code=500, detail="Document inserted but not found")
    return _serialize_doc(saved)


@router.get("/demo/{doc_id}")
async def get_demo_document(doc_id: str) -> dict[str, Any]:
    try:
        db = get_mongo_db()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        object_id = ObjectId(doc_id)
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid Mongo document id") from exc

    doc = await db["atlas_demo"].find_one({"_id": object_id})
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return _serialize_doc(doc)