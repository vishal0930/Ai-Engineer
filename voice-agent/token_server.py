"""
LiveKit token server — issues short-lived room tokens for the frontend.

Run alongside the voice agent:
    python token_server.py

Exposes:
    POST /token   { "room": "...", "identity": "..." } → { "token": "..." }
    GET  /health  → { "status": "ok" }

CORS is open for localhost:3000 (React dev server).
"""

import os
import time
import uuid
import logging
from datetime import timedelta
from typing import Optional

import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from livekit.api import AccessToken, VideoGrants

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

LIVEKIT_API_KEY    = os.getenv("LIVEKIT_API_KEY", "")
LIVEKIT_API_SECRET = os.getenv("LIVEKIT_API_SECRET", "")
TOKEN_SERVER_PORT  = int(os.getenv("TOKEN_SERVER_PORT", 7880))
# Time-to-live for the token in seconds (30 minutes)
TOKEN_TTL = int(os.getenv("TOKEN_TTL_SECONDS", 1800))

if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
    logger.warning(
        "LIVEKIT_API_KEY / LIVEKIT_API_SECRET not set. "
        "Token requests will fail until they are configured in .env."
    )

app = FastAPI(title="LiveKit Token Server", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TokenRequest(BaseModel):
    room: str
    identity: Optional[str] = None
    # which agent use-case to connect to
    use_case: Optional[str] = "voice_agent"  # voice_agent | ph_bot | id_bot


@app.post("/token")
async def issue_token(req: TokenRequest) -> JSONResponse:
    if not LIVEKIT_API_KEY or not LIVEKIT_API_SECRET:
        raise HTTPException(
            status_code=503,
            detail="LIVEKIT_API_KEY and LIVEKIT_API_SECRET must be set in .env",
        )

    identity = req.identity or f"user-{uuid.uuid4().hex[:8]}"

    token = (
        AccessToken(LIVEKIT_API_KEY, LIVEKIT_API_SECRET)
        .with_identity(identity)
        .with_name(identity)
        .with_grants(
            VideoGrants(
                room_join=True,
                room=req.room,
                can_publish=True,
                can_subscribe=True,
            )
        )
       .with_ttl(timedelta(seconds=TOKEN_TTL))
        .to_jwt()
    )

    logger.info(
        f"Token issued: room={req.room} identity={identity} use_case={req.use_case}"
    )
    return JSONResponse({
        "token": token,
        "identity": identity,
        "room": req.room,
        "expires_in": TOKEN_TTL,
    })


@app.get("/health")
async def health() -> JSONResponse:
    configured = bool(LIVEKIT_API_KEY and LIVEKIT_API_SECRET)
    return JSONResponse({
        "status": "ok",
        "livekit_configured": configured,
    })


if __name__ == "__main__":
    uvicorn.run("token_server:app", host="0.0.0.0", port=TOKEN_SERVER_PORT, reload=False)
