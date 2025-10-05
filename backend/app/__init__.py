"""
Voice AI Agent Package

This package contains the Voice AI conversational agent implementation
using LiveKit for real-time audio streaming and AI services for STT/LLM/TTS.
"""

__version__ = "1.0.0"
__author__ = "Voice AI Team"

# Main components
from .agent import VoiceAIAgent
from .config import get_settings
from .llm import LLM
from .fallback_ai import FallbackAI

__all__ = [
    "VoiceAIAgent",
    "get_settings", 
    "LLM",
    "FallbackAI"
]
