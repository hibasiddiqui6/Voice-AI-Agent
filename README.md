# Talk AI - Voice Conversational Agent

A real-time voice AI agent built with LiveKit, FastAPI, and React. Features intelligent turn-taking, real-time speech processing, and seamless voice-to-voice interaction.

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- Python 3.11+
- LiveKit Cloud account

### Setup

1. **Backend Setup**
```bash
cd backend
python -m venv .venv # One time only

# Windows: 
.venv\Scripts\activate
# Linux/Mac: 
source .venv/bin/activate

pip install -r requirements.txt
```

2. **Environment Configuration**
Create `backend/.env`:
```env
# Required
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret
DEEPGRAM_API_KEY=your_deepgram_api_key

# Recommended
GROQ_API_KEY=your_groq_api_key
ELEVENLABS_API_KEY=your_elevenlabs_api_key
ELEVENLABS_VOICE_ID=EXAVITQu4vr4xnSDxMaL
```

3. **Start Services**
```bash
# Backend + Realtime Processor
cd backend

# Windows: 
.venv\Scripts\activate
# Linux/Mac: 
source .venv/bin/activate

python launch.py

# Frontend (separate terminal)
cd frontend
npm install # One time only
npm run dev
```

Open http://localhost:5173 and click "Start" to begin!

## 🤖 Features

- **Real-time voice conversation** - Natural back-and-forth dialogue
- **Smart Voice Activity Detection** - Automatic speech detection and turn-taking
- **Local Whisper STT** - High-quality speech-to-text with anti-hallucination
- **Multiple AI providers** - Groq LLM with ElevenLabs TTS
- **Live transcript** - See conversation history in real-time
- **Auto-continue conversations** - Natural flow until manually stopped

## 🔧 Technical Stack

**Backend:**
- FastAPI - REST API endpoints
- LiveKit - Real-time audio and WebRTC
- Whisper - Local Speech-to-Text (with anti-hallucination)
- Deepgram - Alternative Speech-to-Text
- Groq API - LLM (llama-3.1-8b-instant)
- ElevenLabs - Text-to-Speech

**Frontend:**
- React + TypeScript - User interface
- LiveKit Client - Real-time audio streaming
- Vite - Build tool and dev server

## 🛠️ Project Structure
```
Talk AI/
├── backend/
│   ├── app/
│   │   ├── main.py                    # FastAPI application
│   │   ├── realtime_processor.py     # LiveKit realtime processor
│   │   ├── conversation_pipeline.py  # Conversation management
│   │   ├── stt.py                    # Speech-to-Text
│   │   ├── llm.py                    # LLM integration
│   │   ├── token_manager.py          # LiveKit token generation
│   │   └── config.py                 # Configuration
│   ├── launch.py                     # Start script
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                   # Main React component
│   │   └── voiceManager.ts           # Voice management
│   └── package.json
└── README.md
```

## 🔧 Troubleshooting

**Microphone Issues:**
- Allow microphone access in browser
- Check if another app is using the microphone

**Connection Issues:**
- Verify `.env` file has correct LiveKit credentials
- Ensure backend is running on port 8000
- Check frontend is running on port 5173

**AI Not Responding:**
- Verify API keys are valid
- Check backend logs for errors

## 🚀 Production

Set production environment variables:
```bash
export LIVEKIT_URL=wss://your-production.livekit.cloud
export GROQ_API_KEY=your_production_groq_key
export DEEPGRAM_API_KEY=your_production_deepgram_key
```

## 📝 Author

**Hiba** - Voice AI Agent Developer