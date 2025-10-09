import React, { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import { Room } from 'livekit-client'
import VoiceManager from './voiceManager'

type Turn = { speaker: 'user' | 'ai', text: string }

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

function useLiveKitVoice(url: string | null, token: string | null, transcript: Turn[], setTranscript: React.Dispatch<React.SetStateAction<Turn[]>>, onConversationEnd?: () => void) {
  const [room, setRoom] = useState<Room | null>(null)
  const [connected, setConnected] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [isThinking, setIsThinking] = useState(false)
  const [isAIResponding, setIsAIResponding] = useState(false)
  const voiceManagerRef = useRef<VoiceManager | null>(null)

  useEffect(() => {
    if (!url || !token) return

    const room = new Room()
    let stopped = false

    ;(async () => {
      try {
        console.log('Connecting to LiveKit room:', url)
        await room.connect(url, token)
        console.log('Connected to room')
        setRoom(room)
        setConnected(true)

        // Initialize audio processor
        const voiceManager = new VoiceManager()
        await voiceManager.initialize(
          room,
          (speaker: 'user' | 'ai', text: string) => {
            setTranscript((t) => [...t, { speaker, text }])
          },
          (audioBlob: Blob) => {
            console.log('Audio response received:', audioBlob.size, 'bytes')
          },
          (isListening: boolean) => {
            setIsListening(isListening)
          },
          (isThinking: boolean) => {
            setIsThinking(isThinking)
          },
          (isAIResponding: boolean) => {
            setIsAIResponding(isAIResponding)
          },
          undefined, // onAutoConversationStateChange
          () => {
            // onConversationEnd - show start button when conversation ends
            console.log('Conversation ended, resetting UI state')
            if (onConversationEnd) {
              onConversationEnd()
            }
          }
        )
        voiceManagerRef.current = voiceManager

        // Auto-start the conversation after everything is set up
        setTimeout(() => {
          if (voiceManagerRef.current && room.state === 'connected') {
            console.log('Auto-starting conversation...')
            voiceManagerRef.current.startRecording()
          }
        }, 1500) // Slightly longer delay to ensure everything is ready

        // Handle connection state changes
        room.on('connected', () => {
          console.log('Room connected')
          setConnected(true)
          
          // Backup auto-start in case room connects after our timeout
          setTimeout(() => {
            if (voiceManagerRef.current && !voiceManagerRef.current.getIsListening()) {
              console.log('Backup auto-starting conversation...')
              voiceManagerRef.current.startRecording()
            }
          }, 500)
        })

        room.on('disconnected', () => {
          console.log('Room disconnected')
          setConnected(false)
        })

      } catch (error) {
        console.error('Failed to connect to room:', error)
      }
    })()

    return () => {
      stopped = true
      if (voiceManagerRef.current) {
        voiceManagerRef.current.destroy()
      }
      room.disconnect()
      setConnected(false)
      setRoom(null)
    }
  }, [url, token])

  const startListening = useCallback(() => {
    if (voiceManagerRef.current && !isListening) {
      console.log('Start button clicked - beginning new recording session');
      voiceManagerRef.current.startRecording()
      // isListening will be set by the callback
    }
  }, [isListening])

  const stopListening = useCallback(() => {
    if (voiceManagerRef.current && isListening) {
      voiceManagerRef.current.stopRecording()
      // isListening will be set by the callback
    }
  }, [isListening])

  return { room, connected, isListening, isThinking, isAIResponding, startListening, stopListening, voiceManagerRef }
}

export default function App() {
  const [roomName, setRoomName] = useState('voice-ai-demo')
  const [identity, setIdentity] = useState(() => `user-${Math.floor(Math.random()*10000)}`)
  const [token, setToken] = useState<string | null>(null)
  const [serverUrl, setServerUrl] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const [turns, setTurns] = useState<Turn[]>([])
  const conversationRef = useRef<HTMLDivElement>(null)

  const { connected, isListening, isThinking, isAIResponding, startListening, stopListening, voiceManagerRef } = useLiveKitVoice(serverUrl, token, turns, setTurns, () => {
    // Handle conversation end - show start button
    setRunning(false)
    setToken(null)
    setServerUrl(null)
  })

  // Auto-scroll to bottom when new messages are added
  useEffect(() => {
    if (conversationRef.current) {
      conversationRef.current.scrollTop = conversationRef.current.scrollHeight
    }
  }, [turns])

  const start = useCallback(async () => {
    const { data: cfg } = await axios.get(`${API_BASE}/config/public`)
    const { data } = await axios.post(`${API_BASE}/token`, {
      room_name: roomName,
      identity,
    })
    setServerUrl(data.url)
    setToken(data.token)
    setRunning(true)
  }, [roomName, identity])

  const stop = useCallback(() => {
    // Stop the conversation if it's running
    if (voiceManagerRef.current) {
      voiceManagerRef.current.stopRecording()
    }
    setRunning(false)
    setToken(null)
    setServerUrl(null)
  }, [voiceManagerRef])


  return (
    <div style={{ 
      maxWidth: '100%',
      margin: '0 auto', 
      padding: window.innerWidth <= 768 ? '10px' : '20px',
      fontFamily: 'Inter, system-ui, sans-serif',
      background: 'linear-gradient(135deg, #e3f2fd 0%, #f3e5f5 100%)',
      minHeight: '100vh',
      backgroundAttachment: 'fixed',
      backgroundSize: 'cover',
      backgroundRepeat: 'no-repeat',
      position: 'relative',
      display: 'flex',
      flexDirection: 'column'
    }}>
      {/* Status Indicators - Outside white box */}
      {running && (
        <div style={{
          position: 'absolute',
          top: '20px',
          right: '20px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px',
          zIndex: 10
        }}>
          {/* Connection Status */}
          {!(connected && !isListening && !isThinking && !isAIResponding && !(voiceManagerRef.current?.getAutoContinueEnabled() ?? true)) && (
            <div style={{ 
              padding: '8px 16px',
              background: 'rgba(255, 255, 255, 0.95)',
              borderRadius: '20px',
              border: `2px solid ${connected ? '#28a745' : '#dc3545'}`,
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              boxShadow: '0 4px 12px rgba(0,0,0,0.15)'
            }}>
              <div style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                backgroundColor: connected ? '#28a745' : '#dc3545',
                animation: connected ? 'none' : 'pulse 2s infinite'
              }} />
              <span style={{ 
                fontSize: '14px', 
                fontWeight: '600',
                color: connected ? '#155724' : '#721c24'
              }}>
                {connected ? 'Connected' : 'Connecting...'}
              </span>
            </div>
          )}
          
          {/* Voice Status */}
          {connected && (isListening || isThinking || isAIResponding) && (
            <div style={{ 
              padding: '8px 16px',
              background: isListening 
                ? 'rgba(255, 243, 205, 0.95)' 
                : isThinking 
                ? 'rgba(255, 234, 167, 0.95)' 
                : 'rgba(231, 243, 255, 0.95)',
              borderRadius: '20px',
              border: `2px solid ${isListening ? '#ffc107' : isThinking ? '#fd7e14' : '#17a2b8'}`,
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              boxShadow: '0 4px 12px rgba(0,0,0,0.15)'
            }}>
              <div style={{ fontSize: '16px' }}>
                {isListening ? '🎙️' : isThinking ? '🧠' : '🤖'}
              </div>
              <span style={{ 
                fontSize: '14px', 
                fontWeight: '600',
                color: isListening ? '#856404' : isThinking ? '#e65100' : '#0c5460'
              }}>
                {isListening ? 'Listening...' : isThinking ? 'Thinking...' : 'AI Responding...'}
                {isAIResponding && <span style={{marginLeft: 8, animation: 'pulse 1.5s infinite'}}>●●●</span>}
              </span>
            </div>
          )}
        </div>
      )}
      <div style={{
        background: 'white',
        borderRadius: window.innerWidth <= 768 ? '12px' : '16px',
        padding: window.innerWidth <= 768 ? '20px' : '32px',
        boxShadow: '0 20px 40px rgba(0,0,0,0.1)',
        margin: window.innerWidth <= 768 ? '10px auto' : '20px auto',
        width: '100%',
        maxWidth: 'none',
        flex: 1,
        display: 'flex',
        flexDirection: 'column'
      }}>
        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: '16px' }}>
          <h1 style={{ 
            fontSize: window.innerWidth <= 768 ? '20px' : '24px', 
            fontWeight: '700', 
            color: '#2d3748',
            margin: '0 0 4px 0',
            background: 'linear-gradient(135deg, #1976d2 0%, #424242 100%)',
            WebkitBackgroundClip: 'text',
            WebkitTextFillColor: 'transparent'
          }}>
            Talk AI
          </h1>
        </div>

        {/* Control Button */}
        <div style={{ marginBottom: '16px', textAlign: 'center' }}>
              {!running ? (
                <button 
                  onClick={start}
                  style={{ 
                    padding: window.innerWidth <= 768 ? '16px 32px' : '14px 28px',
                    borderRadius: '12px',
                    border: 'none',
                    background: 'linear-gradient(135deg, #42a5f5 0%, #1976d2 100%)',
                    color: 'white',
                    fontSize: window.innerWidth <= 768 ? '16px' : '18px',
                    fontWeight: '700',
                    cursor: 'pointer',
                    transition: 'transform 0.2s, box-shadow 0.2s',
                    boxShadow: '0 6px 16px rgba(67, 206, 162, 0.4)',
                    width: 'auto'
                  }}
                  onMouseOver={(e) => {
                    const target = e.target as HTMLButtonElement
                    target.style.transform = 'translateY(-2px)'
                    target.style.boxShadow = '0 6px 16px rgba(67, 206, 162, 0.5)'
                  }}
                  onMouseOut={(e) => {
                    const target = e.target as HTMLButtonElement
                    target.style.transform = 'translateY(0)'
                    target.style.boxShadow = '0 4px 12px rgba(67, 206, 162, 0.4)'
                  }}
                >
                  Start
                </button>
              ) : (
                <button 
                  onClick={stop}
                  style={{ 
                    padding: window.innerWidth <= 768 ? '16px 32px' : '14px 28px',
                    borderRadius: '12px',
                    border: 'none',
                    background: 'linear-gradient(135deg, #f56565 0%, #e53e3e 100%)',
                    color: 'white',
                    fontSize: window.innerWidth <= 768 ? '16px' : '18px',
                    fontWeight: '700',
                    cursor: 'pointer',
                    transition: 'transform 0.2s, box-shadow 0.2s',
                    boxShadow: '0 6px 16px rgba(245, 101, 101, 0.4)',
                    width: 'auto'
                  }}
                  onMouseOver={(e) => {
                    const target = e.target as HTMLButtonElement
                    target.style.transform = 'translateY(-2px)'
                    target.style.boxShadow = '0 6px 16px rgba(245, 101, 101, 0.5)'
                  }}
                  onMouseOut={(e) => {
                    const target = e.target as HTMLButtonElement
                    target.style.transform = 'translateY(0)'
                    target.style.boxShadow = '0 4px 12px rgba(245, 101, 101, 0.4)'
                  }}
                >
                  Stop
                </button>
              )}
        </div>
      


        {/* Conversation History */}
        <div style={{ marginBottom: '12px' }}>
            <h3 style={{ 
              fontSize: '16px', 
              fontWeight: '600', 
              color: '#2d3748', 
              margin: '0 0 8px 0',
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}>
              <span>💬</span>
              Conversation
              {turns.length > 0 && (
                <span style={{
                  fontSize: '11px',
                  fontWeight: '500',
                  color: '#4a5568',
                  background: '#f7fafc',
                  padding: '2px 6px',
                  borderRadius: '8px'
                }}>
                  {turns.length}
                </span>
              )}
            </h3>
            <div 
              ref={conversationRef}
              style={{ 
                background: 'white',
                border: '2px solid #e2e8f0',
                borderRadius: '12px',
                padding: '16px',
                height: '400px',
                overflowY: 'auto'
              }}>
              {turns.length === 0 ? (
                <div style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'center',
                  height: '100px',
                  color: '#a0aec0',
                  fontSize: '14px'
                }}>
                  <div style={{ fontSize: '32px', marginBottom: '8px' }}>🎙️</div>
                  <div>Start a conversation</div>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {turns.map((t, i) => (
                    <div key={i} style={{ 
                      padding: '16px 20px', 
                      borderRadius: '16px', 
                      background: t.speaker === 'user' 
                        ? 'linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%)' 
                        : 'linear-gradient(135deg, #f3e5f5 0%, #e1bee7 100%)',
                      alignSelf: t.speaker === 'user' ? 'flex-end' : 'flex-start',
                      maxWidth: '90%',
                      position: 'relative',
                      boxShadow: '0 2px 8px rgba(0,0,0,0.1)'
                    }}>
                      <div style={{ 
                        display: 'flex', 
                        alignItems: 'center', 
                        gap: '8px',
                        marginBottom: '8px'
                      }}>
                        <div style={{ 
                          width: '24px', 
                          height: '24px', 
                          borderRadius: '50%',
                          background: t.speaker === 'user' ? '#1976d2' : '#7e57c2',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: '12px',
                          color: 'white',
                          fontWeight: '600'
                        }}>
                          {t.speaker === 'user' ? '🙋' : '🤖'}
                        </div>
                        <strong style={{ 
                          color: t.speaker === 'user' ? '#0d47a1' : '#512da8',
                          fontSize: '14px',
                          fontWeight: '600'
                        }}>
                          {t.speaker === 'user' ? 'You' : 'AI Agent'}
                        </strong>
                      </div>
                      <div style={{ 
                        color: '#2d3748', 
                        fontSize: '15px',
                        lineHeight: '1.5',
                        fontWeight: '400'
                      }}>
                        {t.text}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
      </div>
    </div>
  )
}