"""
NEXUS AI Audio System Module
============================

Handles text-to-speech and speech recognition functionality with graceful fallbacks.
"""

import os
import sys
import tempfile
import threading
import time
import subprocess
from typing import Optional

try:
    import speech_recognition as sr
except ImportError:
    sr = None

try:
    from groq import Groq
except ImportError:
    Groq = None

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

try:
    from playsound import playsound
except ImportError:
    playsound = None

from .config import PERSONALITIES, AUDIO_CONFIG, RECOGNITION_CONFIG


class AudioSystem:
    """Manages audio input/output for the NEXUS AI assistant."""
    
    def __init__(self):
        self.recognizer = sr.Recognizer() if sr else None
        self.groq_client = None
        self.groq_stt_models = self._resolve_groq_stt_models()
        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if Groq and api_key:
            try:
                self.groq_client = Groq(api_key=api_key)
            except Exception:
                self.groq_client = None
        self._check_audio_capabilities()

    def _resolve_groq_stt_models(self) -> list[str]:
        """Resolve Groq STT model order from env with turbo as default."""
        preferred = os.environ.get("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()
        models = [preferred] if preferred else []
        for candidate in ["whisper-large-v3-turbo", "whisper-large-v3"]:
            if candidate not in models:
                models.append(candidate)
        return models

    def _transcribe_with_groq_audio(self, audio: "sr.AudioData") -> Optional[str]:
        """Transcribe SpeechRecognition audio via Groq Whisper."""
        if not self.groq_client or not sr:
            return None

        wav_data = audio.get_wav_data(convert_rate=16000, convert_width=2)
        for model_name in self.groq_stt_models:
            try:
                transcription = self.groq_client.audio.transcriptions.create(
                    model=model_name,
                    file=("speech.wav", wav_data),
                    language="en",
                    response_format="verbose_json",
                )
                text = str(getattr(transcription, "text", "") or "").strip()
                if text:
                    print(f"👤 You said (Groq {model_name}): {text}")
                    return text
            except Exception as exc:
                print(f"🎤 Groq STT model '{model_name}' failed: {exc}")

        return None
    
    def _check_audio_capabilities(self) -> None:
        """Check and report available audio capabilities."""
        capabilities = []
        if sr:
            capabilities.append("Speech Recognition")
        if self.groq_client:
            capabilities.append("Groq Whisper STT")
        if gTTS:
            capabilities.append("Text-to-Speech")
        if playsound:
            capabilities.append("Audio Playback")
        
        if capabilities:
            print(f"Audio capabilities: {', '.join(capabilities)}")
        else:
            print("Warning: Limited audio capabilities - text-only mode")
    
    def speak(self, text: str, personality: Optional[str] = "friendly") -> None:
        """
        Convert text to speech and play it.
        
        Args:
            text: Text to speak
            personality: Personality mode for response formatting (None for no formatting)
        """
        if personality is not None and personality in PERSONALITIES:
            p = PERSONALITIES[personality]
            prefix = str(p.get("prefix", ""))
            suffix = str(p.get("suffix", ""))
            formatted_text = f"{prefix}{text}{suffix}" if (prefix or suffix) else text
        else:
            # No personality formatting - use text as-is
            formatted_text = text
        
        # Always print for visual feedback (TTS disabled)
        print("NEXUS AI:", formatted_text)
        
        # TTS disabled - only text output
        return
        temp_file.close()
        
        try:
            tts = gTTS(text=formatted_text, lang=AUDIO_CONFIG["language"])
            tts.save(temp_file.name)
            
            # Play in background thread
            thread = threading.Thread(
                target=self._play_and_cleanup,
                args=(temp_file.name,),
                daemon=True
            )
            thread.start()
            
        except Exception as e:
            print(f"TTS Error: {e}")
            self._cleanup_file(temp_file.name)
    
    def _play_and_cleanup(self, file_path: str) -> None:
        """Play audio file and clean up afterwards."""
        try:
            # Try playsound first (suppress MCI errors)
            if playsound:
                try:
                    # Suppress stderr to hide MCI error messages
                    old_stderr = sys.stderr
                    with open(os.devnull, 'w') as devnull:
                        sys.stderr = devnull
                        playsound(file_path)
                    sys.stderr = old_stderr
                except Exception:
                    # Fallback silently
                    self._fallback_audio_play(file_path)
            else:
                self._fallback_audio_play(file_path)
            
            # Small delay to ensure audio completes
            time.sleep(0.5)
            
        except Exception:
            # Silent failure - audio isn't critical
            pass
        finally:
            self._cleanup_file(file_path)
    
    def _fallback_audio_play(self, file_path: str) -> None:
        """Fallback audio playback methods."""
        try:
            if sys.platform.startswith("win"):
                # Use Windows Media Player (more reliable and silent)
                subprocess.run([
                    "powershell", "-WindowStyle", "Hidden", "-c", 
                    f"Add-Type -AssemblyName presentationCore; " +
                    f"$player = New-Object system.windows.media.mediaplayer; " +
                    f"$player.open('{file_path}'); $player.Play(); Start-Sleep 3"
                ], capture_output=True, check=False, timeout=10)
            elif sys.platform.startswith("darwin"):
                subprocess.run(['afplay', file_path], capture_output=True, check=False)
            else:
                subprocess.run(['mpg123', file_path], capture_output=True, check=False)
        except Exception:
            pass  # Silent fallback failure
            pass  # Silent fallback failure
    
    def _cleanup_file(self, file_path: str) -> None:
        """Safely remove temporary audio file."""
        try:
            os.remove(file_path)
        except Exception:
            pass  # File might already be removed or locked
    
    def listen_once(self, timeout: Optional[int] = None) -> Optional[str]:
        """
        Listen for voice input once.
        
        Args:
            timeout: Listening timeout in seconds
            
        Returns:
            Recognized text or None if failed
        """
        if not self.recognizer:
            print("Speech recognition not available")
            return None
        
        timeout = timeout or RECOGNITION_CONFIG["timeout"]
        
        try:
            with sr.Microphone() as source:
                print("🎤 Listening...")
                # Quick ambient noise adjustment for faster response
                self.recognizer.adjust_for_ambient_noise(
                    source, 
                    duration=RECOGNITION_CONFIG["ambient_noise_duration"]
                )
                
                # Listen with phrase timeout for more natural conversation
                audio = self.recognizer.listen(
                    source, 
                    timeout=timeout,
                    phrase_time_limit=RECOGNITION_CONFIG["phrase_timeout"]
                )
            
            # Recognize speech
            groq_text = self._transcribe_with_groq_audio(audio)
            if groq_text:
                return groq_text

            text = self.recognizer.recognize_google(audio)
            print(f"👤 You said (Google fallback): {text}")
            return text
            
        except sr.WaitTimeoutError:
            print("⏰ Listening timeout")
            return None
        except sr.UnknownValueError:
            print("❓ Could not understand audio")
            return None
        except sr.RequestError as e:
            print(f"🚫 Recognition service error: {e}")
            return None
        except Exception as e:
            print(f"🎤 Microphone error: {e}")
            return None
    
    def is_speech_available(self) -> bool:
        """Check if speech recognition is available."""
        return self.recognizer is not None
    
    def is_tts_available(self) -> bool:
        """Check if text-to-speech is available."""
        return gTTS is not None
