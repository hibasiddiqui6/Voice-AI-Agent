from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .config import get_settings
from .token_manager import create_token
import logging
logging.basicConfig(level=logging.INFO)

class TokenRequest(BaseModel):
    room_name: str
    identity: str
    ttl_seconds: int | None = 3600
    metadata: str | None = None

app = FastAPI(title="Voice AI Agent Backend")

# CORS for local dev frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/token")
def issue_token(req: TokenRequest) -> dict:
    settings = get_settings()
    try:
        token = create_token(
        api_key=settings.livekit_api_key,
        api_secret=settings.livekit_api_secret,
        room=req.room_name,
        identity=req.identity,
        ttl_seconds=req.ttl_seconds or 3600,
    )
        return {"token": token, "url": settings.livekit_url}
    except Exception as e:
        logging.exception("Error issuing token")
        raise HTTPException(status_code=500, detail=str(e))

# simple config echo to verify server env
@app.get("/config/public")
def public_config() -> dict:
    settings = get_settings()
    return {
        "livekit_url": settings.livekit_url
    }

