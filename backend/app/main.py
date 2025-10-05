from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .config import get_settings
from .livekit_utils import create_token
from .agent import VoiceAIAgent
import logging
import base64
logging.basicConfig(level=logging.DEBUG)

class TokenRequest(BaseModel):
    room_name: str
    identity: str
    ttl_seconds: int | None = 3600
    metadata: str | None = None

class AudioRequest(BaseModel):
    audio: str  # base64 encoded audio
    room: str


app = FastAPI(title="Voice AI Agent Backend")

# CORS for local dev frontends
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global voice AI agent instance to maintain conversation history
voice_ai_agent = None

def get_voice_ai_agent():
    """Get or create the global voice AI agent instance"""
    global voice_ai_agent
    if voice_ai_agent is None:
        voice_ai_agent = VoiceAIAgent()
    return voice_ai_agent


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/token")
def issue_token(req: TokenRequest) -> dict:
    settings = get_settings()
    logging.debug(f"Request: {req}")
    logging.debug(f"API Key: {settings.livekit_api_key}, Secret: {settings.livekit_api_secret}")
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


@app.post("/process-audio")
async def process_audio(request: AudioRequest) -> dict:
    """Process audio through the voice AI pipeline"""
    try:
        # Decode base64 audio
        audio_data = base64.b64decode(request.audio)
        
        # Get the global voice AI agent instance (maintains conversation history)
        voice_ai = get_voice_ai_agent()
        
        # Process audio through STT → LLM → TTS pipeline
        result = await voice_ai.process_audio(audio_data)
        
        if result:
            # Encode audio response to base64
            audio_response = ""
            if result.get('audio'):
                audio_response = base64.b64encode(result['audio']).decode('utf-8')
            
            return {
                "transcript": result.get('transcript', ''),
                "response": result.get('response', ''),
                "audio": audio_response
            }
        else:
            return {
                "transcript": "",
                "response": "Sorry, I couldn't process that audio.",
                "audio": ""
            }
            
    except Exception as e:
        logging.exception("Error processing audio")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/agent/start")
def start_agent() -> dict:
    # In production, you would run the worker as a separate process or container.
    # For local demo, provide a hint command to run it.
    return {
        "message": "Start the LiveKit Agent worker separately",
        "command": "python -m app"
    }



