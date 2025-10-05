/**
 * Real-time Audio Processor for Voice AI
 * Handles microphone input, VAD, and audio playback
 */

import { Room } from 'livekit-client';

export interface AudioProcessorCallbacks {
  onTranscript?: (speaker: 'user' | 'ai', text: string) => void;
  onAudioResponse?: (audioBlob: Blob) => void;
  onRecordingStateChange?: (isRecording: boolean) => void;
  onProcessingStateChange?: (isProcessing: boolean) => void;
  onAISpeakingStateChange?: (isAISpeaking: boolean) => void;
}

export default class AudioProcessor {
  private mediaRecorder: MediaRecorder | null = null;
  private audioContext: AudioContext | null = null;
  private audioChunks: Blob[] = [];
  private isRecording: boolean = false;
  private isProcessing: boolean = false;
  private autoContinueEnabled: boolean = true;
  private isAISpeaking: boolean = false;
  private shouldAutoContinue: boolean = false; // Flag to auto-continue after AI finishes
  private manuallyStopped: boolean = false; // Flag to track if user manually stopped recording
  private room: Room | null = null;
  private onTranscript: ((speaker: 'user' | 'ai', text: string) => void) | null = null;
  private onAudioResponse: ((audioBlob: Blob) => void) | null = null;
  private onRecordingStateChange: ((isRecording: boolean) => void) | null = null;
  private onProcessingStateChange: ((isProcessing: boolean) => void) | null = null;
  private onAISpeakingStateChange: ((isAISpeaking: boolean) => void) | null = null;
  
  // VAD parameters
  private silenceThreshold: number = 5000; // ms of silence before stopping (increased further)
  private minRecordingTime: number = 1500;  // ms minimum recording time (slightly reduced)
  private silenceTimer: number | null = null;
  private lastSpeechTime: number = 0;
  private audioLevelChecker: (() => void) | null = null;
  private speechDetectionThreshold: number = 18; // Balanced threshold to avoid noise
  private consecutiveSpeechFrames: number = 0; // Count consecutive frames above threshold
  private minSpeechFrames: number = 5; // Need at least 5 frames to confirm actual speech
  private highSpeechThreshold: number = 25; // Higher threshold for strong speech detection

  async initialize(room: Room, onTranscript: (speaker: 'user' | 'ai', text: string) => void, onAudioResponse: (audioBlob: Blob) => void, onRecordingStateChange?: (isRecording: boolean) => void, onProcessingStateChange?: (isProcessing: boolean) => void, onAISpeakingStateChange?: (isAISpeaking: boolean) => void): Promise<boolean> {
    this.room = room;
    this.onTranscript = onTranscript;
    this.onAudioResponse = onAudioResponse;
    this.onRecordingStateChange = onRecordingStateChange || null;
    this.onProcessingStateChange = onProcessingStateChange || null;
    this.onAISpeakingStateChange = onAISpeakingStateChange || null;
    
    try {
      // Get microphone access with better audio quality
      const stream = await navigator.mediaDevices.getUserMedia({ 
        audio: {
          sampleRate: 44100,  // Higher sample rate
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        } 
      });
      
      // Set up MediaRecorder for audio capture
      this.mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
        audioBitsPerSecond: 64000  // Higher bit rate
      });
      
      this.setupMediaRecorder();
      console.log('Audio processor initialized');
      return true;
    } catch (error) {
      console.error('Failed to initialize audio processor:', error);
      return false;
    }
  }

  private setupMediaRecorder(): void {
    if (!this.mediaRecorder) return;

    this.mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        this.audioChunks.push(event.data);
      }
    };

    this.mediaRecorder.onstop = () => {
      this.processAudioChunks();
    };

    // Set up audio level monitoring for VAD
    this.setupAudioLevelMonitoring();
  }

  private setupAudioLevelMonitoring(): void {
    if (!this.mediaRecorder || !this.mediaRecorder.stream) return;

    const audioContext = new (window.AudioContext || (window as any).webkitAudioContext)();
    const source = audioContext.createMediaStreamSource(this.mediaRecorder.stream);
    const analyser = audioContext.createAnalyser();
    
    analyser.fftSize = 256;
    source.connect(analyser);
    
    const dataArray = new Uint8Array(analyser.frequencyBinCount);
    
      const checkAudioLevel = () => {
        if (!this.isRecording || this.isAISpeaking || this.isProcessing) return;
      
      analyser.getByteFrequencyData(dataArray);
      const average = dataArray.reduce((a, b) => a + b) / dataArray.length;
      
      // Log audio level every 30 frames (about once per second)
      if (Math.random() < 0.03) { // 3% chance = roughly every 30 frames
        console.log(`Audio level: ${average.toFixed(1)} (threshold: ${this.speechDetectionThreshold})`);
      }
      
          if (average > this.speechDetectionThreshold) {
            this.consecutiveSpeechFrames++;
            
            // Strong speech gets confirmed faster, weak speech needs more frames
            const isStrongSpeech = average > this.highSpeechThreshold;
            const requiredFrames = isStrongSpeech ? 3 : this.minSpeechFrames;
            
            // Only confirm speech after enough consecutive frames above threshold
            if (this.consecutiveSpeechFrames >= requiredFrames) {
              this.lastSpeechTime = Date.now();
              this.clearSilenceTimer();
              console.log(`Speech confirmed! Audio level: ${average.toFixed(1)} (${this.consecutiveSpeechFrames} frames, strong: ${isStrongSpeech})`);
            } else if (this.consecutiveSpeechFrames === 1 || this.consecutiveSpeechFrames % 3 === 0) {
              console.log(`Potential speech: ${average.toFixed(1)} (${this.consecutiveSpeechFrames}/${requiredFrames} frames needed)`);
            }
          } else {
            this.consecutiveSpeechFrames = 0; // Reset counter when below threshold
          }
          
          if (this.isRecording && this.lastSpeechTime > 0 && Date.now() - this.lastSpeechTime > this.silenceThreshold) {
            // Only stop if we've been recording for minimum time AND we detected speech at some point
            const recordingDuration = Date.now() - this.lastSpeechTime;
            if (recordingDuration >= this.minRecordingTime) {
              console.log(`Silence detected after ${recordingDuration}ms, stopping recording`);
              this.stopRecordingNaturally();
            } else {
              console.log(`Recording too short (${recordingDuration}ms), continuing...`);
            }
          }
      
      requestAnimationFrame(checkAudioLevel);
    };
    
    this.audioLevelChecker = checkAudioLevel;
  }

  startRecording(): void {
    if (this.isRecording || this.isProcessing) return;
    
    this.audioChunks = [];
    this.isRecording = true;
    this.manuallyStopped = false; // Reset manual stop flag
    this.isAISpeaking = false; // Reset AI speaking flag
    if (this.onAISpeakingStateChange) {
      this.onAISpeakingStateChange(false);
    }
    this.lastSpeechTime = Date.now();
    
    // Notify UI that recording has started
    if (this.onRecordingStateChange) {
      this.onRecordingStateChange(true);
    }
    
    // Re-enable auto-continue when starting conversation
    this.autoContinueEnabled = true;
    
    // Start recording
    if (this.mediaRecorder) {
      this.mediaRecorder.start(100); // Collect data every 100ms
    }
    
    // Start audio level monitoring
    if (this.audioLevelChecker) {
      this.audioLevelChecker();
    }
    
    console.log('Started recording - speak now!');
    
    // No maximum recording time - users can speak as long as they need
    // Recording will only stop on silence detection or manual stop
  }

  // Public getter for autoContinueEnabled
  getAutoContinueEnabled(): boolean {
    return this.autoContinueEnabled;
  }

  // Public getter for processing state
  getIsProcessing(): boolean {
    return this.isProcessing;
  }

  // Public getter for AI speaking state
  getIsAISpeaking(): boolean {
    return this.isAISpeaking;
  }

  // Public getter for recording state
  getIsRecording(): boolean {
    return this.isRecording;
  }

  stopRecording(): void {
    console.log('STOP BUTTON PRESSED - Immediately stopping all recording activity');
    
    // IMMEDIATELY stop all recording activity - no conditions
    this.isRecording = false;
    this.manuallyStopped = true;
    this.autoContinueEnabled = false;
    this.shouldAutoContinue = false;
    this.isProcessing = false;
    this.isAISpeaking = false; // Reset AI speaking state immediately
    
    // Notify React about state changes
    if (this.onRecordingStateChange) {
      this.onRecordingStateChange(false);
    }
    if (this.onProcessingStateChange) {
      this.onProcessingStateChange(false);
    }
    if (this.onAISpeakingStateChange) {
      this.onAISpeakingStateChange(false);
    }
    
    // Clear all audio data and reset counters
    this.audioChunks = [];
    this.consecutiveSpeechFrames = 0;
    this.lastSpeechTime = 0;
    
    // Clear any timers
    this.clearSilenceTimer();
    
    // Stop media recorder immediately
    if (this.mediaRecorder) {
      if (this.mediaRecorder.state === 'recording') {
        this.mediaRecorder.stop();
      }
    }
    
    // Notify UI that recording has stopped
    if (this.onRecordingStateChange) {
      this.onRecordingStateChange(false);
    }
    
    console.log('All recording stopped - user has full control');
  }

  private stopRecordingNaturally(): void {
    if (!this.isRecording) return;
    
    this.isRecording = false;
    this.manuallyStopped = false; // Keep as natural stop
    this.clearSilenceTimer();
    
    if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
      this.mediaRecorder.stop();
    }
    
    // Notify UI that recording has stopped naturally
    if (this.onRecordingStateChange) {
      this.onRecordingStateChange(false);
    }
    
    console.log('Stopped recording naturally - will process audio');
  }

  private clearSilenceTimer(): void {
    if (this.silenceTimer) {
      clearTimeout(this.silenceTimer);
      this.silenceTimer = null;
    }
  }

  private async processAudioChunks(): Promise<void> {
    if (this.audioChunks.length === 0) {
      this.isProcessing = false; // Ensure we clear processing state
      if (this.onProcessingStateChange) {
        this.onProcessingStateChange(false);
      }
      return;
    }
    
    this.isProcessing = true;
    if (this.onProcessingStateChange) {
      this.onProcessingStateChange(true);
    }
    console.log('Starting audio processing...');
    
    try {
      // Create audio blob
      const audioBlob = new Blob(this.audioChunks, { type: 'audio/webm;codecs=opus' });
      
      // Check if audio is too short (likely just silence from partial recording)
      if (audioBlob.size < 8000) { // Less than ~8KB is likely just silence
        console.log('Audio too short, skipping processing');
        this.isProcessing = false;
        if (this.onProcessingStateChange) {
          this.onProcessingStateChange(false);
        }
        this.audioChunks = [];
        return;
      }
      
      // Convert to base64 for transmission
      const arrayBuffer = await audioBlob.arrayBuffer();
      const base64Audio = btoa(String.fromCharCode(...new Uint8Array(arrayBuffer)));
      
      // Send to backend for processing
      await this.sendAudioToBackend(base64Audio);
      
    } catch (error) {
      console.error('Error processing audio:', error);
    } finally {
      this.isProcessing = false;
      if (this.onProcessingStateChange) {
        this.onProcessingStateChange(false);
      }
      this.audioChunks = [];
    }
  }

  private async sendAudioToBackend(audioData: string): Promise<void> {
    // Don't process if recording was manually stopped by user
    if (this.manuallyStopped || !this.autoContinueEnabled) {
      console.log('Skipping audio processing - conversation was manually stopped');
      return;
    }
    
    try {
      const response = await fetch('http://localhost:8000/process-audio', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          audio: audioData,
          room: this.room?.name || 'voice-ai-demo'
        })
      });

      if (response.ok) {
        const result = await response.json();
        
        if (result.transcript) {
          console.log('Transcript:', result.transcript);
          if (this.onTranscript) {
            this.onTranscript('user', result.transcript);
          }
        } else {
          // No speech detected
          console.log('No speech detected');
        }
        
        if (result.response) {
          console.log('AI Response:', result.response);
          if (this.onTranscript) {
            this.onTranscript('ai', result.response);
          }
        }
        
        if (result.audio) {
          await this.playAudioResponse(result.audio);
        }
        
        // Auto-start listening again after AI response (only if response is not an error and auto-continue is enabled)
        const isErrorResponse = result.response && (
          result.response.toLowerCase().includes("didn't catch") || 
          result.response.toLowerCase().includes("sorry") ||
          result.response.toLowerCase().includes("trouble processing") ||
          result.response.toLowerCase().includes("couldn't process")
        );
        
        // Check if user indicated conversation should end
        const userTranscript = result.transcript?.toLowerCase() || '';
        const isConversationEnding = userTranscript.includes('bye') || 
                                    userTranscript.includes('goodbye') || 
                                    userTranscript.includes('see you') ||
                                    userTranscript.includes('good night') ||
                                    userTranscript.includes('goodnight') ||
                                    userTranscript.includes('talk to you later') ||
                                    userTranscript.includes('catch you later');
        
        // Check if AI response indicates conversation ending
        const aiResponse = result.response?.toLowerCase() || '';
        const aiIndicatesEnding = aiResponse.includes('bye') ||
                                 aiResponse.includes('goodbye') ||
                                 aiResponse.includes('goodnight') ||
                                 aiResponse.includes('sweet dreams') ||
                                 aiResponse.includes('see you') ||
                                 aiResponse.includes('rest well');
        
        // Only process auto-continue logic if not manually stopped
        if (!this.manuallyStopped && this.autoContinueEnabled) {
          if (result.response && !isErrorResponse && !isConversationEnding && !aiIndicatesEnding) {
            // Only auto-continue if conversation isn't ending naturally
            this.shouldAutoContinue = true;
            console.log('Marked for auto-continue after AI finishes speaking');
          } else {
            if (isConversationEnding || aiIndicatesEnding) {
              console.log('Conversation ending detected - not auto-continuing');
              this.autoContinueEnabled = false; // Disable auto-continue for natural conversation ending
              this.manuallyStopped = false; // Reset manual stop flag for natural ending
              this.isProcessing = false; // Clear processing state when conversation ends
              if (this.onProcessingStateChange) {
                this.onProcessingStateChange(false);
              }
            } else {
              console.log('Not auto-continuing - error response or other issue:', result.response);
            }
          }
        } else {
          console.log('Not auto-continuing - conversation was manually stopped');
        }
        
      }
    } catch (error) {
      console.error('Error sending audio to backend:', error);
    }
  }

  private async playAudioResponse(audioBase64: string): Promise<void> {
    try {
      // Set AI speaking flag to prevent recording during playback
      this.isAISpeaking = true;
      if (this.onAISpeakingStateChange) {
        this.onAISpeakingStateChange(true);
      }
      console.log('AI is speaking - microphone disabled');
      
      // Convert base64 to audio blob
      const audioData = atob(audioBase64);
      const audioArray = new Uint8Array(audioData.length);
      for (let i = 0; i < audioData.length; i++) {
        audioArray[i] = audioData.charCodeAt(i);
      }
      
      const audioBlob = new Blob([audioArray], { type: 'audio/mpeg' });
      const audioUrl = URL.createObjectURL(audioBlob);
      
      // Play audio
      const audio = new Audio(audioUrl);
      audio.onended = () => {
        URL.revokeObjectURL(audioUrl);
        
        // Only re-enable microphone if user hasn't manually stopped
        if (!this.manuallyStopped) {
          console.log('AI finished speaking - microphone re-enabled');
          
          // Auto-continue if marked for it
          if (this.shouldAutoContinue && this.autoContinueEnabled) {
            console.log('Auto-starting next listening session...');
            this.shouldAutoContinue = false; // Reset flag
            
            // Clear AI speaking state with a small delay to prevent UI flash
            setTimeout(() => {
              this.isAISpeaking = false;
              if (this.onAISpeakingStateChange) {
                this.onAISpeakingStateChange(false);
              }
            }, 100); // Small delay to prevent flash
            
            setTimeout(() => {
              if (!this.isRecording && !this.isProcessing) {
                this.startRecording();
              }
            }, 500); // Small delay to ensure clean state
          } else {
            // Conversation ended naturally - clear AI speaking state immediately
            this.isAISpeaking = false;
            if (this.onAISpeakingStateChange) {
              this.onAISpeakingStateChange(false);
            }
            
            // Ensure processing state is cleared
            this.isProcessing = false;
            if (this.onProcessingStateChange) {
              this.onProcessingStateChange(false);
            }
            console.log('Conversation ended naturally - processing state cleared');
          }
        } else {
          console.log('AI finished speaking but user manually stopped - not re-enabling microphone');
          
          // Clear AI speaking state immediately for manual stops
          this.isAISpeaking = false;
          if (this.onAISpeakingStateChange) {
            this.onAISpeakingStateChange(false);
          }
          
          this.isProcessing = false; // Clear processing state for manual stops too
          if (this.onProcessingStateChange) {
            this.onProcessingStateChange(false);
          }
        }
      };
      
      await audio.play();
      
      if (this.onAudioResponse) {
        this.onAudioResponse(audioBlob);
      }
      
    } catch (error) {
      // Re-enable microphone on any error
      this.isAISpeaking = false;
      console.log('AI audio error - microphone re-enabled');
      console.error('Error playing audio response:', error);
    }
  }

  destroy(): void {
    this.stopRecording();
    this.clearSilenceTimer();
    
    if (this.mediaRecorder && this.mediaRecorder.stream) {
      this.mediaRecorder.stream.getTracks().forEach(track => track.stop());
    }
    
    if (this.audioContext) {
      this.audioContext.close();
    }
  }

  disableAutoContinue(): void {
    this.autoContinueEnabled = false;
    console.log('Auto-continue disabled');
  }

  enableAutoContinue(): void {
    this.autoContinueEnabled = true;
    console.log('Auto-continue enabled');
  }
}
