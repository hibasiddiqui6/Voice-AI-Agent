# BrainCX Voice AI Agent

A real-time voice conversational AI agent built with LiveKit, FastAPI, and React. Features intelligent turn-taking, multiple AI provider fallbacks, and seamless voice-to-voice interaction.

## 🚀 Quick Start

### Prerequisites
- Node.js 18+
- Python 3.11+
- LiveKit Cloud account

### Setup

1. **Backend Setup**
```bash
cd backend
python -m venv .venv # Only the first time

# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

pip install -r requirements.txt
```

2. **Create Environment File**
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

SYSTEM_PROMPT="You are a helpful AI assistant. Be conversational and helpful."
```

3. **Start Backend**
```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. **Start Frontend**
```bash
cd frontend
npm install # Only the first time
npm run dev
```

Open http://localhost:5173 and click "Start" to begin!

## ⚙️ Configuration

### Required API Keys
- **LiveKit**: [LiveKit Cloud](https://cloud.livekit.io/) - Free real-time audio infrastructure
- **Deepgram**: [Deepgram Console](https://console.deepgram.com/) - Speech-to-Text (free tier available)
- **Groq API**: [Groq Console](https://console.groq.com/) - Fast LLM (free tier available)

### Optional API Keys
- **ElevenLabs**: [ElevenLabs](https://elevenlabs.io/) - Premium Text-to-Speech (free tier available)
- **Hugging Face**: [Hugging Face](https://huggingface.co/settings/tokens) - Backup LLM

## 🤖 Features

- ✅ **Real-time voice conversation** - Natural back-and-forth dialogue
- ✅ **Smart Voice Activity Detection** - Automatic speech detection and turn-taking
- ✅ **Multiple AI providers** - Groq → Hugging Face → FallbackAI fallbacks
- ✅ **Auto-continue conversations** - Natural flow until manually stopped
- ✅ **Live transcript** - See conversation history in real-time
- ✅ **High-quality TTS** - ElevenLabs premium voices with gTTS fallback

## 🔧 Technical Stack

### Backend
- **FastAPI 0.112.2** - REST API endpoints
- **LiveKit >=0.12.0** - Real-time audio and WebRTC
- **Deepgram SDK 3.x** - Speech-to-Text (nova-2 model)
- **Groq API** - Primary LLM (llama-3.1-8b-instant)
- **FallbackAI** - Intelligent template-based fallback

### Frontend
- **React 18.3.1** - User interface
- **LiveKit Client 2.2.4** - Real-time audio streaming
- **TypeScript 5.5.4** - Type-safe development
- **Vite 5.4.2** - Build tool and dev server

## 🎮 Usage

1. **Start** - Click "Start" to begin recording
2. **Speak naturally** - System detects when you finish speaking
3. **Listen to AI response** - AI responds with voice and text
4. **Continue conversation** - Say "continue" to extend responses
5. **Stop when done** - Click "Stop" to end session

## 🔧 Troubleshooting

### Common Issues

**Microphone Permission Denied**
- Allow microphone access in browser
- Check if another app is using the microphone

**Connection Issues**
- Verify `.env` file has correct LiveKit credentials
- Ensure backend is running on port 8000
- Check frontend is running on port 5173

**Speech Not Detected**
- Speak clearly at normal volume
- Reduce background noise
- Check microphone levels

**AI Not Responding**
- Verify Groq API key is valid
- Check backend logs for errors
- FallbackAI should activate if Groq fails

### Debug Mode
```bash
cd backend
uvicorn app.main:app --reload --log-level debug
```

## 🛠️ Project Structure
```
BrainCX Voice AI Agent/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI application
│   │   ├── agent.py             # Voice AI agent logic
│   │   ├── llm.py               # LLM integration
│   │   ├── fallback_ai.py       # Fallback AI system
│   │   └── config.py            # Configuration
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Main React component
│   │   └── audioProcessor.ts    # Audio processing & VAD
│   └── package.json
└── README.md
```

## 🚀 Production Deployment

### Environment Variables
```bash
export LIVEKIT_URL=wss://your-production.livekit.cloud
export GROQ_API_KEY=your_production_groq_key
export DEEPGRAM_API_KEY=your_production_deepgram_key
```

### Docker (Optional)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install -r requirements.txt
COPY backend/ .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Security
- Use environment variables for API keys
- Implement rate limiting for production
- Use HTTPS/WSS for secure connections
- Monitor API usage and costs