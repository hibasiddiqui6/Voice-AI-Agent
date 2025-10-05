# Voice AI Conversational Agent

A real-time voice conversational AI agent built with LiveKit, FastAPI, and React. Features natural turn-taking, multiple AI providers, and seamless voice-to-voice interaction.

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- Python 3.11+
- LiveKit Cloud account (or local LiveKit server)

### 1. Backend Setup
```bash
cd backend
# Create virtual environment (first time only)
python -m venv .venv
# Activate virtual environment
# Windows:
.venv\Scripts\activate.bat
# Linux/Mac:
source .venv/bin/activate
# Install dependencies
pip install -r requirements.txt
# Create .env file with your API keys (see Configuration section),
# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Frontend Setup
```bash
cd frontend
# Install dependencies (first time only)
npm install
# Start development server
npm run dev
```
Open http://localhost:5173 in your browser.

## ⚙️ Configuration

Create `backend/.env` file with your API keys:

```env
# LiveKit (Required)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret

# Speech-to-Text (Required)
DEEPGRAM_API_KEY=your_deepgram_api_key

# AI Language Model (Required - choose one or more)
GROQ_API_KEY=your_groq_api_key
HUGGINGFACE_API_TOKEN=your_huggingface_token

# Text-to-Speech (improves voice quality)
ELEVENLABS_API_KEY=your_elevenlabs_api_key
ELEVENLABS_VOICE_ID=Rachel  # Optional: Rachel, Adam, Antoni, Arnold, Domi, Elli

# System Prompt
SYSTEM_PROMPT="You are a helpful AI assistant. You can help with any topic - cooking, programming, travel, fitness, general questions, advice, or just have a friendly conversation. Be conversational and helpful."
```

## 🤖 AI Providers

### Primary LLM: Groq API
- **Model**: `llama-3.1-8b-instant`
- **Features**: Fast, free, reliable
- **Fallback**: Hugging Face → SmartAI

### Speech-to-Text: Deepgram
- **Model**: `nova-2`
- **Features**: High accuracy, real-time processing

### Text-to-Speech: ElevenLabs + gTTS
- **Primary**: ElevenLabs (high quality, natural voices)
- **Fallback**: gTTS (free, reliable backup)

## 🎯 How It Works

1. **Frontend** captures microphone audio and sends to backend
2. **Backend** processes audio through STT → LLM → TTS pipeline
3. **LiveKit** handles real-time audio streaming and session management
4. **VAD (Voice Activity Detection)** detects user speech and pauses
5. **Turn-taking logic** prevents overlapping speech and enables natural conversation flow

## 🎤 Features

- ✅ **Real-time voice conversation** - Natural back-and-forth dialogue
- ✅ **Voice Activity Detection** - Automatic speech detection and turn-taking
- ✅ **Multiple AI providers** - Groq, Hugging Face, and SmartAI fallbacks
- ✅ **Conversation context** - AI remembers previous exchanges
- ✅ **Continue requests** - Say "continue" to extend previous responses
- ✅ **Auto-continue** - Conversation flows naturally until manually stopped
- ✅ **Live transcript** - See conversation history in real-time
- ✅ **Error handling** - Graceful fallbacks when services are unavailable

## 🔧 Technical Stack

### Backend
- **FastAPI** - REST API and WebSocket endpoints
- **LiveKit Server SDK** - Real-time audio sessions
- **Deepgram** - Speech-to-Text
- **Groq API** - Primary LLM (llama-3.1-8b-instant)
- **Hugging Face** - Fallback LLM
- **SmartAI** - Template-based fallback system
- **gTTS** - Text-to-Speech

### Frontend
- **React** - User interface
- **LiveKit Web SDK** - Real-time audio streaming
- **TypeScript** - Type-safe development
- **Web Audio API** - Audio processing and VAD

## 🎮 Usage

1. **Start the conversation** - Click "Start" to begin recording
2. **Speak naturally** - The system will detect when you finish speaking
3. **Listen to AI response** - AI will respond with voice and text
4. **Continue conversation** - Say "continue" to extend responses
5. **Stop when done** - Click "Stop" to end the session

## 📝 System Prompt

The AI's behavior is controlled by the `SYSTEM_PROMPT` in your `.env` file. This is set once at session start and remains consistent throughout the conversation. The default is a general-purpose assistant that can help with any topic.

## 🛠️ Development

### Project Structure
```
backend/
├── app/
│   ├── __init__.py          # Package initialization
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration management
│   ├── agent.py             # Voice AI agent logic
│   ├── llm.py               # Language model integration
│   ├── smart_ai.py          # Fallback AI system
│   └── livekit_utils.py     # LiveKit utilities
└── requirements.txt         # Python dependencies

frontend/
├── src/
│   ├── App.tsx              # Main React component
│   ├── audioProcessor.ts    # Audio processing and VAD
│   └── main.tsx             # React entry point
└── package.json             # Node.js dependencies
```

### Key Features Implemented
- ✅ Voice Activity Detection with configurable thresholds
- ✅ Turn-taking logic to prevent speech overlap
- ✅ Multiple AI provider fallbacks for reliability
- ✅ Conversation context preservation
- ✅ Real-time audio streaming via LiveKit
- ✅ Error handling and graceful degradation


