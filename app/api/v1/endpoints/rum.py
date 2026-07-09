from fastapi import APIRouter

router = APIRouter()


@router.get("/snippet")
def rum_snippet() -> dict:
    return {
        "snippet": "import { onLCP, onFID, onCLS, onFCP, onTTFB, onINP } from 'web-vitals';\nconst APP_ID='your-app-id';",
        "beacon_endpoint": "/api/v1/rum/beacon",
    }


@router.post("/beacon")
def rum_beacon(payload: dict) -> dict:
    return {"accepted": True, "payload": payload}
