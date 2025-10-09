/**
 * Real-time Audio Processor for Voice AI using LiveKit Web SDK
 * Handles direct microphone streaming to LiveKit room
 */

import { Room, Track, RemoteAudioTrack, LocalAudioTrack } from 'livekit-client';

export interface AudioProcessorCallbacks {
  onTranscript?: (speaker: 'user' | 'ai', text: string) => void;
  onRecordingStateChange?: (isListening: boolean) => void;
  onThinkingStateChange?: (isThinking: boolean) => void;
  onAIRespondingStateChange?: (isAIResponding: boolean) => void;
}

export default class AudioProcessor {
  private room: Room | null = null;
  private microphoneTrack: LocalAudioTrack | null = null;
  private isListening: boolean = false;
  private isThinking: boolean = false;
  private isAIResponding: boolean = false;
  private autoContinueEnabled: boolean = true;
  private manuallyStopped: boolean = false;
  private inAutoConversation: boolean = false;
  private conversationHistory: Array<{speaker: 'user' | 'ai', text: string}> = [];
  
  // Audio chunking state
  private audioChunks: Map<string, string> = new Map();
  private audioMetadata: { totalChunks: number; totalSize: number; chunkSize: number } | null = null;
  private streamingAudio: boolean = false;
  private audioContext: AudioContext | null = null;
  private audioBuffer: AudioBuffer | null = null;
  private audioTimeoutId: number | null = null;
  private processingTimeoutId: number | null = null;
  private chunkRetryTimeoutId: number | null = null;
  private progressivePlaybackStarted: boolean = false;
  private currentAudioElement: HTMLAudioElement | null = null;
  
  // Pending response state
  private pendingAIResponse: { transcript: string; aiResponse: string } | null = null;
  
  // Callbacks
  private onTranscript: ((speaker: 'user' | 'ai', text: string) => void) | null = null;
  private onRecordingStateChange: ((isListening: boolean) => void) | null = null;
  private onThinkingStateChange: ((isThinking: boolean) => void) | null = null;
  private onAIRespondingStateChange: ((isAIResponding: boolean) => void) | null = null;
  private onAutoConversationStateChange: ((inAutoConversation: boolean) => void) | null = null;
  private onConversationEnd: (() => void) | null = null;
  
  async initialize(room: Room, onTranscript: (speaker: 'user' | 'ai', text: string) => void, onAudioResponse: (audioBlob: Blob) => void, onRecordingStateChange?: (isListening: boolean) => void, onThinkingStateChange?: (isThinking: boolean) => void, onAIRespondingStateChange?: (isAIResponding: boolean) => void, onAutoConversationStateChange?: (inAutoConversation: boolean) => void, onConversationEnd?: () => void): Promise<boolean> {
    this.room = room;
    this.onTranscript = (speaker: 'user' | 'ai', text: string) => {
      // Add to our internal conversation history
      this.addToConversationHistory(speaker, text);
      // Call the original callback
      onTranscript(speaker, text);
    };
    // Note: onAudioResponse is ignored since we use LiveKit audio tracks
    this.onRecordingStateChange = onRecordingStateChange || null;
    this.onThinkingStateChange = onThinkingStateChange || null;
    this.onAIRespondingStateChange = onAIRespondingStateChange || null;
    this.onAutoConversationStateChange = onAutoConversationStateChange || null;
    this.onConversationEnd = onConversationEnd || null;
    
    console.log('AudioProcessor initialized with room:', room.name);
    
    try {
      // Set up LiveKit room event handlers
      this.setupLiveKitRoomHandlers();
      
      // Create microphone track for real-time streaming
      await this.createMicrophoneTrack();
      
      return true;
    } catch (error) {
      console.error('Failed to initialize LiveKit audio processor:', error);
      return false;
    }
  }

  private async createMicrophoneTrack(): Promise<void> {
    try {
      console.log('Creating microphone track for LiveKit...');
      
      // Use the reference code approach with createLocalAudioTrack
      const { createLocalAudioTrack, LocalAudioTrack } = await import('livekit-client');
      
      // Create audio track with specific constraints (from reference code)
      const micTrack = await createLocalAudioTrack({
        echoCancellation: true,
        noiseSuppression: false,
        autoGainControl: true,
        sampleRate: 48000,
        channelCount: 1,
      });
      
      console.log('Microphone track settings:', {
        deviceId: micTrack.mediaStreamTrack.getSettings().deviceId,
        sampleRate: micTrack.mediaStreamTrack.getSettings().sampleRate,
        autoGainControl: micTrack.mediaStreamTrack.getSettings().autoGainControl,
        echoCancellation: micTrack.mediaStreamTrack.getSettings().echoCancellation,
        noiseSuppression: micTrack.mediaStreamTrack.getSettings().noiseSuppression,
      });
      
      this.microphoneTrack = micTrack as LocalAudioTrack;
      console.log('Microphone track created successfully with reference code approach');
      
    } catch (error) {
      console.error('Error creating microphone track:', error);
      throw error;
    }
  }

  private setupLiveKitRoomHandlers(): void {
    if (!this.room) return;

    console.log('Setting up LiveKit room handlers for room:', this.room.name);

    // Handle track subscriptions (AI responses)
    this.room.on('trackSubscribed', (track, publication, participant) => {
      console.log('Track subscribed:', {
        kind: publication.kind,
        participant: participant.identity,
        isAgent: participant.isAgent,
        source: publication.source
      });
      
      if (publication.kind === Track.Kind.Audio) {
        // Check if this is from the AI agent
        if (participant.identity.includes('agent') || 
            participant.isAgent) {
          console.log('AI audio track detected, setting up playback');
          this.handleAIAudioTrack(track as RemoteAudioTrack);
        } else {
          console.log('Non-AI audio track ignored');
        }
      }
    });

    // Handle track publications (when tracks are published to room)
    this.room.on('trackPublished', (publication, participant) => {
      console.log('Track published:', {
        kind: publication.kind,
        participant: participant.identity,
        isAgent: participant.isAgent,
        source: publication.source
      });
    });

    // Handle data messages from backend (responses) - Enhanced logging and handling
    this.room.on('dataReceived', (payload: Uint8Array, participant: any, kind: any, topic: string | undefined) => {
      console.log('Data received:', { topic, participant: participant?.identity, size: payload.length, kind });
      
      if (topic === 'voice_ai_response') {
        try {
          const responseData = JSON.parse(new TextDecoder().decode(payload));
          console.log('Received voice AI response:', responseData);
          
          // Clear processing timeout since we got a response
          if (this.processingTimeoutId) {
            clearTimeout(this.processingTimeoutId);
            this.processingTimeoutId = null;
          }
          
          // Handle the backend response
          this.handleBackendResponse(responseData.transcript, responseData.ai_response);
        } catch (error) {
          console.error('Error parsing voice AI response:', error);
        }
      } else if (topic === 'audio_data') {
        // Handle audio data from backend
        console.log('Received audio data from backend - setting processing state');
        this.isThinking = true;
        if (this.onThinkingStateChange) {
          this.onThinkingStateChange(true);
        }
      } else if (topic === 'processing_state') {
        // Handle processing state signal from backend
        console.log('Received processing state signal from backend');
        
        // Stop recording if still active
        if (this.isListening) {
          console.log('Stopping recording due to processing state signal');
          this.stopRecording(false); // Automatic stop, not manual
        }
        
        this.isThinking = true;
        if (this.onThinkingStateChange) {
          this.onThinkingStateChange(true);
        }
        
        // Set timeout to detect STT failures (15 seconds)
        if (this.processingTimeoutId) {
          clearTimeout(this.processingTimeoutId);
        }
        this.processingTimeoutId = window.setTimeout(() => {
          if (this.isThinking && !this.isAIResponding) {
            console.warn('Processing timeout - likely STT failure, restarting recording');
            this.handleSTTFailure();
          }
        }, 15000); // 15 second timeout for processing
      } else if (topic === 'ai_audio_metadata') {
        // Handle audio chunk metadata
        try {
          const metadata = JSON.parse(new TextDecoder().decode(payload));
          console.log('Received audio metadata:', metadata);
          this.audioMetadata = {
            totalChunks: metadata.total_chunks,
            totalSize: metadata.total_size,
            chunkSize: metadata.chunk_size
          };
          this.audioChunks.clear(); // Clear previous chunks
          this.progressivePlaybackStarted = false; // Reset progressive state
          console.log(`Expecting ${metadata.total_chunks} audio chunks`);
          
          // Set timeout to handle missing chunks (30 seconds)
          if (this.audioTimeoutId) {
            clearTimeout(this.audioTimeoutId);
          }
          this.audioTimeoutId = window.setTimeout(() => {
            if (this.audioChunks.size < metadata.total_chunks) {
              const missingChunks = [];
              for (let i = 0; i < metadata.total_chunks; i++) {
                if (!this.audioChunks.has(i.toString())) {
                  missingChunks.push(i);
                }
              }
              console.warn(`Audio timeout - missing chunks: ${missingChunks.join(', ')} (${missingChunks.length}/${metadata.total_chunks})`);
              console.log('Proceeding with incomplete audio due to timeout');
              this.finalizeStreamingAudio();
            }
          }, 30000); // 30 second timeout - more time for chunk delivery
        } catch (error) {
          console.error('Error processing audio metadata:', error);
        }
      } else if (topic === 'ai_audio_chunk') {
        // Handle audio chunk with streaming
        try {
          const chunkData = JSON.parse(new TextDecoder().decode(payload));
          console.log(`Received audio chunk ${chunkData.chunk_index + 1}/${chunkData.total_chunks}`);
          
          // Validate chunk index
          if (chunkData.chunk_index < 0 || chunkData.chunk_index >= chunkData.total_chunks) {
            console.error(`Invalid chunk index: ${chunkData.chunk_index} (expected 0-${chunkData.total_chunks - 1})`);
            return;
          }
          
          // Store the chunk
          this.audioChunks.set(chunkData.chunk_index.toString(), chunkData.data);
          
          // Check if we have all chunks for final reconstruction
          if (this.audioChunks.size === chunkData.total_chunks) {
            console.log('All audio chunks received, finalizing audio...');
            // Clear timeouts since we have all chunks
            if (this.audioTimeoutId) {
              clearTimeout(this.audioTimeoutId);
              this.audioTimeoutId = null;
            }
            if (this.chunkRetryTimeoutId) {
              clearTimeout(this.chunkRetryTimeoutId);
              this.chunkRetryTimeoutId = null;
            }
            
            // Only finalize if progressive playback hasn't started yet
            if (!this.progressivePlaybackStarted) {
              this.finalizeStreamingAudio();
            } else {
              console.log('Progressive playback already started, skipping finalization to avoid overlap');
            }
          } else {
            // Wait for complete audio before playing - no progressive streaming
            const isComplete = this.audioChunks.size === chunkData.total_chunks;
            if (isComplete && !this.progressivePlaybackStarted) {
              console.log(` Complete audio received (${this.audioChunks.size}/${chunkData.total_chunks} chunks) - playing complete audio`);
              this.progressivePlaybackStarted = true;
              this.finalizeStreamingAudio();
            } else if (!isComplete) {
              console.log(`Waiting for complete audio: ${this.audioChunks.size}/${chunkData.total_chunks} chunks (${Math.round(this.audioChunks.size/chunkData.total_chunks*100)}%)`);
            }
            // Log missing chunks for debugging
            const missingChunks = [];
            for (let i = 0; i < chunkData.total_chunks; i++) {
              if (!this.audioChunks.has(i.toString())) {
                missingChunks.push(i);
              }
            }
            if (missingChunks.length > 0) {
              const progress = Math.round((chunkData.total_chunks - missingChunks.length) / chunkData.total_chunks * 100);
              console.log(`Audio progress: ${progress}% (${chunkData.total_chunks - missingChunks.length}/${chunkData.total_chunks} chunks received)`);
              console.log(`Missing chunks: ${missingChunks.join(', ')}`);
              
              // If we're close to having all chunks (missing 3 or fewer), extend timeout
              if (missingChunks.length <= 3) {
                console.log('Close to complete, extending timeout by 10 seconds...');
                if (this.audioTimeoutId) {
                  clearTimeout(this.audioTimeoutId);
                }
                this.audioTimeoutId = window.setTimeout(() => {
                  if (this.audioChunks.size < chunkData.total_chunks) {
                    const stillMissing = [];
                    for (let i = 0; i < chunkData.total_chunks; i++) {
                      if (!this.audioChunks.has(i.toString())) {
                        stillMissing.push(i);
                      }
                    }
                    console.warn(`Extended timeout reached - still missing: ${stillMissing.join(', ')} (${stillMissing.length}/${chunkData.total_chunks})`);
                    console.log('Proceeding with incomplete audio due to extended timeout');
                    this.finalizeStreamingAudio();
                  }
                }, 10000); // 10 more seconds for the final few chunks
              }
              
              // If we have missing chunks, set up a retry check
              if (missingChunks.length > 0) {
                if (this.chunkRetryTimeoutId) {
                  clearTimeout(this.chunkRetryTimeoutId);
                }
                this.chunkRetryTimeoutId = window.setTimeout(() => {
                  const currentMissing = [];
                  for (let i = 0; i < chunkData.total_chunks; i++) {
                    if (!this.audioChunks.has(i.toString())) {
                      currentMissing.push(i);
                    }
                  }
                  if (currentMissing.length > 0) {
                    console.warn(`Chunk retry timeout - still missing: ${currentMissing.join(', ')} (${currentMissing.length}/${chunkData.total_chunks})`);
                    // Could implement retry request to backend here if needed
                  }
                }, 5000); // Check again in 5 seconds
              }
            }
          }
        } catch (error) {
          console.error('Error processing audio chunk:', error);
        }
      } else if (topic === 'ai_audio_response') {
        // Handle AI audio response from backend (legacy single message)
        console.log('Received AI audio response from backend, payload type:', typeof payload, 'length:', payload.length);
        try {
          // Ensure payload is Uint8Array
          let audioData: Uint8Array;
          if (payload instanceof Uint8Array) {
            audioData = payload;
          } else if (Array.isArray(payload)) {
            audioData = new Uint8Array(payload);
          } else {
            console.error('Unexpected payload type for audio data:', typeof payload);
            return;
          }
          
          // Convert to base64 for audio playback
          const audioBase64 = btoa(String.fromCharCode(...audioData));
          console.log(' Converted audio to base64, length:', audioBase64.length);
          this.playAudioResponse(audioBase64);
        } catch (error) {
          console.error('Error processing AI audio response:', error);
        }
      } else {
        console.log('Unknown data topic:', topic, 'from', participant?.identity, 'payload preview:', payload.slice(0, 50));
      }
    });
  }

  private handleAIAudioTrack(track: RemoteAudioTrack): void {
    try {
      console.log('Handling AI audio track from LiveKit');
      
      // Set up audio element to play AI responses
      const audioElement = track.attach();
      audioElement.setAttribute('data-livekit-track', 'true');
      document.body.appendChild(audioElement);
      
      // Set audio element properties for better playback
      audioElement.volume = 1.0;
      audioElement.autoplay = true;
      
      // Handle when AI starts responding
      track.on('unmuted', () => {
        console.log('AI started responding');
        this.isAIResponding = true;
        if (this.onAIRespondingStateChange) {
          this.onAIRespondingStateChange(true);
        }
      });
      
      // Handle when AI stops responding
      track.on('muted', () => {
        console.log(' AI finished responding');
        this.isAIResponding = false;
        if (this.onAIRespondingStateChange) {
          this.onAIRespondingStateChange(false);
        }
        
        // Auto-continue if enabled and conversation isn't ending
        if (this.autoContinueEnabled && !this.manuallyStopped) {
          const isConversationEnding = this.checkConversationEnding();
          
          if (!isConversationEnding) {
            console.log('Auto-continuing conversation after AI finished responding...');
            setTimeout(() => {
              if (!this.isListening && !this.isThinking) {
                this.startRecording();
              }
            }, 500);
          } else {
            console.log('👋 Conversation ending detected, not auto-continuing');
            this.autoContinueEnabled = false;
            // Notify UI that conversation has ended
            if (this.onConversationEnd) {
              this.onConversationEnd();
            }
          }
        }
      });
      
      // Handle track ended event
      track.on('ended', () => {
        console.log(' AI audio track ended');
        this.isAIResponding = false;
        if (this.onAIRespondingStateChange) {
          this.onAIRespondingStateChange(false);
        }
        
        // Auto-continue conversation
        if (this.autoContinueEnabled && !this.manuallyStopped) {
          const isConversationEnding = this.checkConversationEnding();
          
          if (!isConversationEnding) {
            console.log('Auto-continuing conversation after track ended...');
            setTimeout(() => {
              if (!this.isListening && !this.isThinking) {
                this.startRecording();
              }
            }, 500);
          } else {
            this.autoContinueEnabled = false;
          }
        }
      });
      
      // Clean up when track is unpublished (use 'muted' event as fallback)
      track.on('muted', () => {
        // Additional cleanup logic can go here if needed
        console.log(' AI audio track muted');
      });
      
    } catch (error) {
      console.error('Error handling AI audio track:', error);
    }
  }

  async startRecording(): Promise<void> {
    if (this.isListening || this.isThinking || this.isAIResponding || !this.room) {
      console.log('🎤 Cannot start recording - state check failed:', {
        isListening: this.isListening,
        isThinking: this.isThinking,
        isAIResponding: this.isAIResponding,
        hasRoom: !!this.room
      });
      return;
    }
    
    try {
      this.isListening = true;
      this.manuallyStopped = false;
      this.isAIResponding = false;
      this.autoContinueEnabled = true;
      
      // Notify UI
      if (this.onRecordingStateChange) {
        this.onRecordingStateChange(true);
      }
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(false);
      }
      
      // Create a fresh microphone track for each recording session
      console.log('🎤 Creating fresh microphone track for recording...');
      await this.createMicrophoneTrack();
      
      // Publish microphone track to LiveKit room for real-time streaming
      if (this.microphoneTrack) {
        await this.room.localParticipant.publishTrack(this.microphoneTrack, {
          name: 'user-microphone',
          source: Track.Source.Microphone
        });
      } else {
        throw new Error('Failed to create microphone track');
      }
      
      console.log('✅ Microphone track published to LiveKit room - LiveKit will handle VAD and turn-taking');
      
    } catch (error) {
      console.error('Failed to start LiveKit audio streaming:', error);
      this.isListening = false;
      if (this.onRecordingStateChange) {
        this.onRecordingStateChange(false);
      }
    }
  }

  async stopRecording(manualStop: boolean = true): Promise<void> {
    if (!this.room || !this.microphoneTrack) {
      return;
    }
    
    try {
      console.log('🛑 Stopping LiveKit audio streaming...', manualStop ? '(manual)' : '(automatic)');
      
      // Stop LiveKit audio streaming
      await this.room.localParticipant.unpublishTrack(this.microphoneTrack);
      
      // Update state
      this.isListening = false;
      
      // Only set manuallyStopped if this is a manual stop
      if (manualStop) {
        this.manuallyStopped = true;
        this.inAutoConversation = false; // Clear auto-conversation flag when manually stopped
        if (this.onAutoConversationStateChange) {
          this.onAutoConversationStateChange(false);
        }
      }
      
      if (this.onRecordingStateChange) {
        this.onRecordingStateChange(false);
      }
      
      console.log('✅ LiveKit audio streaming stopped');
      
    } catch (error) {
      console.error('Failed to stop LiveKit audio streaming:', error);
    }
  }

  private handleBackendResponse(transcript: string, aiResponse: string): void {
    try {
      console.log('📝 Backend response received, storing for later display:', { transcript, aiResponse });
      
      // Store the response but don't display it yet - wait for complete audio
      this.pendingAIResponse = { transcript, aiResponse };
      
      // Always show user transcript immediately
      if (transcript) {
        this.addToConversationHistory('user', transcript);
        if (this.onTranscript) {
          this.onTranscript('user', transcript);
        }
      }
      
      // Don't show AI response or change states yet - wait for complete audio
      console.log('📝 AI response stored, waiting for complete audio before displaying');
      
    } catch (error) {
      console.error('Error handling backend response:', error);
    }
  }

  private addToConversationHistory(speaker: 'user' | 'ai', text: string): void {
    this.conversationHistory.push({speaker, text});
    
    // Keep only last 20 messages to prevent memory buildup
    if (this.conversationHistory.length > 20) {
      this.conversationHistory = this.conversationHistory.slice(-20);
    }
  }

  getConversationHistory(): {speaker: 'user' | 'ai', text: string}[] {
    return [...this.conversationHistory];
  }

  // Public getter for autoContinueEnabled
  getAutoContinueEnabled(): boolean {
    return this.autoContinueEnabled;
  }

  // Public getter for isListening
  getIsListening(): boolean {
    return this.isListening;
  }

  // Public getter for isThinking
  getisThinking(): boolean {
    return this.isThinking;
  }

  // Public getter for isAIResponding
  getisAIResponding(): boolean {
    return this.isAIResponding;
  }

  // Public getter for auto conversation state
  getInAutoConversation(): boolean {
    return this.inAutoConversation;
  }


  private async playAudioResponse(audioBase64: string): Promise<void> {
    try {
      console.log(' Playing audio response from backend...', 'base64 length:', audioBase64.length);
      
      // Stop microphone immediately when AI starts responding
      if (this.isListening) {
        console.log(' Stopping microphone for AI response');
        this.stopRecording(false); // Automatic stop, not manual
      }
      
      // Set AI responding state
      this.isAIResponding = true;
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(true);
      }
      
      // Convert base64 to audio blob
      const audioData = atob(audioBase64);
      const audioArray = new Uint8Array(audioData.length);
      for (let i = 0; i < audioData.length; i++) {
        audioArray[i] = audioData.charCodeAt(i);
      }
      
      console.log(' Created audio array, length:', audioArray.length);
      
      const audioBlob = new Blob([audioArray], { type: 'audio/mpeg' });
      const audioUrl = URL.createObjectURL(audioBlob);
      
      console.log(' Created audio blob, size:', audioBlob.size, 'URL:', audioUrl);
      
      // Create and play audio element
      const audio = new Audio(audioUrl);
      audio.setAttribute('data-livekit-track', 'true');
      
      // Track current audio element for smart progressive
      this.currentAudioElement = audio;
      
      audio.onended = () => {
        console.log(' Audio playback finished');
        URL.revokeObjectURL(audioUrl);
        this.currentAudioElement = null;
        
        // Clear AI responding state
        this.isAIResponding = false;
        if (this.onAIRespondingStateChange) {
          this.onAIRespondingStateChange(false);
        }
        
        // Auto-continue conversation ONLY after AI finishes responding
        console.log(' AI finished responding, ready for next turn');
        this.autoContinueConversation();
      };
      
      audio.onerror = (error) => {
        console.error('Audio playback error:', error);
        URL.revokeObjectURL(audioUrl);
        this.currentAudioElement = null;
        
        // Clear AI responding state on error
        this.isAIResponding = false;
        if (this.onAIRespondingStateChange) {
          this.onAIRespondingStateChange(false);
        }
        
        // Auto-continue conversation
        this.autoContinueConversation();
      };
      
      await audio.play();
      console.log(' Audio playback started');
      
    } catch (error) {
      console.error('Error playing audio response:', error);
      
      // Clear AI responding state on error
      this.isAIResponding = false;
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(false);
      }
      
      // Auto-continue conversation
      this.autoContinueConversation();
    }
  }

  private autoContinueConversation(): void {
    console.log('Auto-continue check:', {
      autoContinueEnabled: this.autoContinueEnabled,
      manuallyStopped: this.manuallyStopped,
      isListening: this.isListening,
      isThinking: this.isThinking,
      isAIResponding: this.isAIResponding
    });
    
    if (this.autoContinueEnabled && !this.manuallyStopped) {
      const isConversationEnding = this.checkConversationEnding();
      
      if (!isConversationEnding) {
        console.log('Auto-continuing conversation - starting recording...');
        setTimeout(() => {
          // Only start recording if we're not already recording, processing, or AI responding
          if (!this.isListening && !this.isThinking && !this.isAIResponding) {
            console.log('🎤 Starting recording for next turn');
            this.inAutoConversation = true; // Set auto-conversation flag
            if (this.onAutoConversationStateChange) {
              this.onAutoConversationStateChange(true);
            }
            this.startRecording();
          } else {
            console.log('🎤 Not starting recording - state check failed:', {
              isListening: this.isListening,
              isThinking: this.isThinking,
              isAIResponding: this.isAIResponding
            });
          }
        }, 1000); // Give a bit more time for state to settle
      } else {
        console.log('👋 Conversation ending detected, not auto-continuing');
        this.autoContinueEnabled = false;
	this.inAutoConversation = false; // Reset auto-conversation state
        if (this.onAutoConversationStateChange) {
          this.onAutoConversationStateChange(false);
        }
        // Notify UI that conversation has ended
        if (this.onConversationEnd) {
          this.onConversationEnd();
        }
      }
    } else {
      console.log('Auto-continue disabled:', {
        autoContinueEnabled: this.autoContinueEnabled,
        manuallyStopped: this.manuallyStopped
      });
    }
  }


  private startProgressivePlayback(): void {
    try {
      if (!this.audioMetadata) {
        console.error('No audio metadata for progressive playback');
        return;
      }

      console.log(' Starting progressive audio playback...');
      
      // Display pending AI response immediately
      if (this.pendingAIResponse) {
        console.log('📝 Displaying AI response for progressive playback');
        if (this.pendingAIResponse.aiResponse) {
          this.addToConversationHistory('ai', this.pendingAIResponse.aiResponse);
          if (this.onTranscript) {
            this.onTranscript('ai', this.pendingAIResponse.aiResponse);
          }
        }
        this.pendingAIResponse = null;
      }
      
      // Set processing state to false and AI responding to true
      this.isThinking = false;
      if (this.onThinkingStateChange) {
        this.onThinkingStateChange(false);
      }
      
      this.isAIResponding = true;
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(true);
      }
      
      // Play available audio chunks
      this.playProgressiveAudio();
      
    } catch (error) {
      console.error('Error starting progressive playback:', error);
    }
  }

  private playProgressiveAudio(): void {
    try {
      if (!this.audioMetadata) {
        console.error('No audio metadata for progressive playback');
        return;
      }

      // Smart progressive: play available chunks and update as more arrive
      this.playAvailableChunks();
      
    } catch (error) {
      console.error('Error playing progressive audio:', error);
    }
  }

  private playAvailableChunks(): void {
    try {
      if (!this.audioMetadata) {
        console.error('No audio metadata for progressive playback');
        return;
      }

      // Build audio from available chunks only
      let audioBase64 = '';
      const availableChunks = [];
      const missingChunks = [];
      
      for (let i = 0; i < this.audioMetadata.totalChunks; i++) {
        const chunk = this.audioChunks.get(i.toString());
        if (chunk) {
          audioBase64 += chunk;
          availableChunks.push(i);
        } else {
          missingChunks.push(i);
        }
      }
      
      if (availableChunks.length === 0) {
        console.log(' No chunks available yet, waiting...');
        return;
      }
      
      console.log(` Smart progressive: playing ${availableChunks.length}/${this.audioMetadata.totalChunks} chunks (${missingChunks.length} missing): ${missingChunks.join(', ')}`);
      
      // Check if we have complete audio (all chunks)
      const isComplete = availableChunks.length === this.audioMetadata.totalChunks;
      
      // Only play if we don't have a current audio element OR if we have complete audio
      if (!this.currentAudioElement || isComplete) {
        if (isComplete) {
          console.log(` Complete audio available (${availableChunks.length}/${this.audioMetadata.totalChunks} chunks) - updating to full audio`);
        }
        
        // Stop current audio if playing
        if (this.currentAudioElement) {
          this.currentAudioElement.pause();
          this.currentAudioElement = null;
        }
        
        // Play available audio
        this.playAudioResponse(audioBase64);
      } else {
        // If audio is already playing and we don't have complete audio, don't restart it
        // This prevents the repetition issue where the first word gets repeated
        console.log(` Audio already playing, skipping update to prevent repetition`);
      }
      
    } catch (error) {
      console.error('Error playing available chunks:', error);
    }
  }

  private getCurrentChunkCount(): number {
    // Estimate current chunk count based on audio duration
    if (!this.currentAudioElement) return 0;
    
    const duration = this.currentAudioElement.duration;
    const chunkDuration = this.audioMetadata ? (this.audioMetadata.chunkSize / 60000) : 0; // Rough estimate
    return Math.floor(duration / chunkDuration);
  }

  private handleSTTFailure(): void {
    try {
      console.log('Handling STT failure - resetting state and restarting recording');
      
      // Clear any pending timeouts
      if (this.processingTimeoutId) {
        clearTimeout(this.processingTimeoutId);
        this.processingTimeoutId = null;
      }
      if (this.audioTimeoutId) {
        clearTimeout(this.audioTimeoutId);
        this.audioTimeoutId = null;
      }
      
      // Reset states
      this.isThinking = false;
      this.isAIResponding = false;
      this.pendingAIResponse = null;
      this.audioChunks.clear();
      this.audioMetadata = null;
      
      // Notify UI of state changes
      if (this.onThinkingStateChange) {
        this.onThinkingStateChange(false);
      }
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(false);
      }
      
      // If we're in an auto-conversation, restart recording
      if (this.inAutoConversation && !this.manuallyStopped) {
        console.log('Auto-restarting recording after STT failure');
        setTimeout(() => {
          this.startRecording();
        }, 500); // Small delay to ensure state is reset
      } else {
        console.log('Ready for manual recording after STT failure');
      }
    } catch (error) {
      console.error('Error handling STT failure:', error);
    }
  }

  private finalizeStreamingAudio(): void {
    try {
      // Clear any pending timeouts
      if (this.audioTimeoutId) {
        clearTimeout(this.audioTimeoutId);
        this.audioTimeoutId = null;
      }
      if (this.chunkRetryTimeoutId) {
        clearTimeout(this.chunkRetryTimeoutId);
        this.chunkRetryTimeoutId = null;
      }
      
      if (!this.audioMetadata) {
        // Fallback to regular reconstruction if streaming wasn't started
        this.reconstructAndPlayAudio();
        return;
      }

      // Reconstruct the complete audio from all chunks
      let audioBase64 = '';
      const missingChunks = [];
      for (let i = 0; i < this.audioMetadata.totalChunks; i++) {
        const chunk = this.audioChunks.get(i.toString());
        if (!chunk) {
          missingChunks.push(i);
          console.warn(`⚠️ Missing chunk ${i}, will attempt to play incomplete audio`);
        } else {
          audioBase64 += chunk;
        }
      }
      
      if (missingChunks.length > 0) {
        console.warn(`⚠️ Playing incomplete audio - missing ${missingChunks.length}/${this.audioMetadata.totalChunks} chunks: ${missingChunks.join(', ')}`);
      }

      console.log(` Complete audio ready: ${audioBase64.length} base64 chars, expected ${this.audioMetadata.totalSize} bytes`);
      
      // Now display the pending AI response since complete audio is ready
      if (this.pendingAIResponse) {
        console.log('📝 Displaying pending AI response now that complete audio is ready');
        
        // Add AI response to conversation history and display it
        if (this.pendingAIResponse.aiResponse) {
          this.addToConversationHistory('ai', this.pendingAIResponse.aiResponse);
          if (this.onTranscript) {
            this.onTranscript('ai', this.pendingAIResponse.aiResponse);
          }
        }
        
        // Clear pending response
        this.pendingAIResponse = null;
      }
      
      // Now that complete audio is ready, clear processing state and start AI responding
      this.isThinking = false;
      if (this.onThinkingStateChange) {
        this.onThinkingStateChange(false);
      }
      
      // Clear processing timeout since we're moving to AI responding
      if (this.processingTimeoutId) {
        clearTimeout(this.processingTimeoutId);
        this.processingTimeoutId = null;
      }
      
      // Set AI responding state and play complete audio
      this.isAIResponding = true;
      if (this.onAIRespondingStateChange) {
        this.onAIRespondingStateChange(true);
      }
      
      console.log(' Playing complete audio response...');
      this.playAudioResponse(audioBase64);
      
      // Clear the chunks and metadata
      this.audioChunks.clear();
      this.audioMetadata = null;
      this.streamingAudio = false;
      
    } catch (error) {
      console.error('Error finalizing streaming audio:', error);
      // Clear state on error
      this.audioChunks.clear();
      this.audioMetadata = null;
      this.streamingAudio = false;
    }
  }

  private reconstructAndPlayAudio(): void {
    try {
      if (!this.audioMetadata) {
        console.error('No audio metadata available for reconstruction');
        return;
      }

      // Reconstruct the base64 audio string
      let audioBase64 = '';
      for (let i = 0; i < this.audioMetadata.totalChunks; i++) {
        const chunk = this.audioChunks.get(i.toString());
        if (!chunk) {
          console.error(`Missing chunk ${i}`);
          return;
        }
        audioBase64 += chunk;
      }

      console.log(` Reconstructed audio: ${audioBase64.length} base64 chars, expected ${this.audioMetadata.totalSize} bytes`);
      
      // Stop microphone before playing AI response
      if (this.isListening) {
        console.log(' Stopping microphone for AI response (from reconstruction)');
        this.stopRecording(false); // Automatic stop, not manual
      }
      
      // Play the reconstructed audio
      this.playAudioResponse(audioBase64);
      
      // Clear the chunks and metadata
      this.audioChunks.clear();
      this.audioMetadata = null;
      
    } catch (error) {
      console.error('Error reconstructing audio:', error);
      // Clear state on error
      this.audioChunks.clear();
      this.audioMetadata = null;
    }
  }

  private checkConversationEnding(): boolean {
    // Simple conversation ending detection based on recent messages
    const recentMessages = this.conversationHistory.slice(-3);
    const endingPhrases = [
      'goodbye', 'bye', 'see you', 'talk to you later', 'farewell',
      'have a good day', 'have a nice day', 'take care'
    ];
    
    const hasEndingPhrase = recentMessages.some(msg => 
      endingPhrases.some(phrase => 
        msg.text.toLowerCase().includes(phrase)
      )
    );
    
    if (hasEndingPhrase) {
      console.log('👋 Conversation ending detected in messages:', recentMessages.map(m => m.text));
    }
    
    return hasEndingPhrase;
  }


  destroy(): void {
    if (this.microphoneTrack) {
      this.microphoneTrack.stop();
      this.microphoneTrack = null;
    }
    
    // Clean up any remaining audio elements
    const audioElements = document.querySelectorAll('audio[data-livekit-track]');
    audioElements.forEach(element => {
      if (element.parentNode) {
        element.parentNode.removeChild(element);
      }
    });
    
    this.room = null;
    this.isListening = false;
    this.isAIResponding = false;
    this.isThinking = false;
    this.streamingAudio = false;
    this.audioChunks.clear();
    this.audioMetadata = null;
  }
}