from functools import lru_cache
from pydantic_settings import BaseSettings
from pydantic import Field

class Settings(BaseSettings):
    # LiveKit
    livekit_url: str = Field("ws://localhost:7880", env="LIVEKIT_URL")
    livekit_api_key: str = Field("devkey", env="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field("secret", env="LIVEKIT_API_SECRET")

    # API Keys 
    deepgram_api_key: str | None = Field(None, env="DEEPGRAM_API_KEY")
    huggingface_api_token: str | None = Field(None, env="HUGGINGFACE_API_TOKEN")
    groq_api_key: str | None = Field(None, env="GROQ_API_KEY")
    elevenlabs_api_key: str | None = Field(None, env="ELEVENLABS_API_KEY")
    elevenlabs_voice_id: str = Field("EXAVITQu4vr4xnSDxMaL", env="ELEVENLABS_VOICE_ID")  # Sarah voice

    # System prompt (one-time at session start)
    system_prompt: str = Field(
        "You are a helpful AI assistant. You can help with any topic - cooking, programming, travel, general questions, advice, or just have a friendly conversation. Be conversational and helpful.", env="SYSTEM_PROMPT"
    )

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()



