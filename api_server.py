#!/usr/bin/env python3
"""
NexusAI API Server
==================

FastAPI-based HTTP server that exposes the NexusAI assistant
as a REST API for the Nexus frontend to connect to.

Usage:
    python api_server.py
    python api_server.py --port 8000
    python api_server.py --use-ai --ai-key YOUR_KEY
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path


def _load_local_env(env_path: str) -> None:
    """Load KEY=VALUE pairs from a .env file into os.environ if missing."""
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, 'r', encoding='utf-8') as env_file:
            for raw_line in env_file:
                line = raw_line.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception:
        pass

# Add src directory to path
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

# Load .env file
_DOTENV_PATH = str(Path(__file__).parent / ".env")
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_DOTENV_PATH)
except ImportError:
    _load_local_env(_DOTENV_PATH)


try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel
    import uvicorn
except ImportError:
    print("❌ Missing dependencies. Install them with:")
    print("   pip install fastapi uvicorn[standard]")
    sys.exit(1)

try:
    from groq import Groq
except ImportError:
    Groq = None

from jarvis import JarvisAssistant, PERSONALITIES

# ─── Pydantic Models ─────────────────────────────────────────────

class CommandRequest(BaseModel):
    command: str
    personality: str | None = None

class CommandResponse(BaseModel):
    response: str
    timestamp: float
    personality: str
    backend_connected: bool = True

class StatusResponse(BaseModel):
    status: str
    version: str
    personality: str
    ai_enabled: bool
    tts_enabled: bool
    uptime: float
    commands_processed: int
    available_personalities: list[str]
    tts_enabled: bool = False

class PersonalityRequest(BaseModel):
    personality: str

class PersonalityResponse(BaseModel):
    success: bool
    personality: str
    message: str

class ContextSummaryResponse(BaseModel):
    turns_loaded: int
    export_hint: str
    import_hint: str

class ContextExportRequest(BaseModel):
    path: str | None = None

class ContextImportRequest(BaseModel):
    path: str | None = None
    merge: bool = True

# ─── App Setup ────────────────────────────────────────────────────

app = FastAPI(
    title="NexusAI API",
    description="REST API for the NexusAI Desktop Assistant",
    version="2.0.0",
)

# CORS — allow the Nexus frontend (Vite dev, Tauri desktop, etc.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://[::]:8080",
        "https://tauri.localhost",   # Tauri desktop app
        "tauri://localhost",         # Tauri protocol
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Global State ─────────────────────────────────────────────────

assistant: JarvisAssistant | None = None
server_start_time: float = 0
commands_processed: int = 0

# ─── Speech Recognition State ────────────────────────────────────

import threading

class SpeechState:
    """Manages backend speech recognition state."""
    def __init__(self):
        self.is_listening = False
        self.transcript = ""
        self.is_final = False
        self.error = None
        self._thread = None
        self._stop_event = threading.Event()
        self._groq_client = None
        self._groq_models = self._resolve_groq_stt_models()

        api_key = os.environ.get("GROQ_API_KEY", "").strip()
        if Groq and api_key:
            try:
                self._groq_client = Groq(api_key=api_key)
            except Exception:
                self._groq_client = None

    def _resolve_groq_stt_models(self) -> list[str]:
        """Resolve Groq STT model order from env with turbo as default."""
        preferred = os.environ.get("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()
        models = [preferred] if preferred else []
        for candidate in ["whisper-large-v3-turbo", "whisper-large-v3"]:
            if candidate not in models:
                models.append(candidate)
        return models

    def _transcribe_with_groq(self, wav_data: bytes) -> str | None:
        """Transcribe WAV bytes with Groq Whisper models."""
        if not self._groq_client:
            return None

        for model_name in self._groq_models:
            try:
                transcription = self._groq_client.audio.transcriptions.create(
                    model=model_name,
                    file=("speech.wav", wav_data),
                    language="en",
                    response_format="verbose_json",
                )
                text = str(getattr(transcription, "text", "") or "").strip()
                if text:
                    print(f"🎤 Backend mic result (Groq {model_name}): {text}")
                    return text
            except Exception as exc:
                print(f"🎤 Groq STT model '{model_name}' failed: {exc}")

        return None
    
    def start(self):
        if self.is_listening:
            return
        self.transcript = ""
        self.is_final = False
        self.error = None
        self.is_listening = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._listen, daemon=True)
        self._thread.start()
    
    def stop(self):
        self._stop_event.set()
        self.is_listening = False
    
    def _listen(self):
        """Capture mic audio and transcribe with Groq first, then legacy fallbacks."""
        try:
            import sounddevice as sd
            import numpy as np
            import io
            import wave
            import json
            import urllib.request
            import urllib.parse
            
            RATE = 16000
            CHANNELS = 1
            CHUNK_DURATION = 0.1  # 100ms chunks
            CHUNK_SAMPLES = int(RATE * CHUNK_DURATION)
            SILENCE_THRESHOLD = 500  # RMS threshold for silence
            SILENCE_DURATION = 1.5   # Seconds of silence before stopping
            MAX_DURATION = 15        # Max recording duration
            SPEECH_START_TIMEOUT = 8  # Max wait for speech to begin
            
            frames = []
            silence_chunks = 0
            max_silence_chunks = int(SILENCE_DURATION / CHUNK_DURATION)
            max_chunks = int(MAX_DURATION / CHUNK_DURATION)
            speech_started = False
            start_timeout_chunks = int(SPEECH_START_TIMEOUT / CHUNK_DURATION)
            chunk_count = 0
            
            print("🎤 Backend mic: Listening (sounddevice)...")
            
            def audio_callback(indata, frame_count, time_info, status):
                nonlocal silence_chunks, speech_started, chunk_count
                if self._stop_event.is_set():
                    raise sd.CallbackAbort()
                
                # Calculate RMS volume
                rms = np.sqrt(np.mean(indata ** 2)) * 32768
                
                if rms > SILENCE_THRESHOLD:
                    speech_started = True
                    silence_chunks = 0
                else:
                    if speech_started:
                        silence_chunks += 1
                
                frames.append(indata.copy())
                chunk_count += 1
            
            # Record with callback
            with sd.InputStream(
                samplerate=RATE,
                channels=CHANNELS,
                dtype='float32',
                blocksize=CHUNK_SAMPLES,
                callback=audio_callback
            ):
                while not self._stop_event.is_set():
                    import time as t
                    t.sleep(CHUNK_DURATION)
                    
                    # Check if speech started then silence detected
                    if speech_started and silence_chunks >= max_silence_chunks:
                        print("🎤 Silence detected, processing...")
                        break
                    
                    # Check max duration
                    if chunk_count >= max_chunks:
                        print("🎤 Max duration reached, processing...")
                        break
                    
                    # Check if waiting too long for speech
                    if not speech_started and chunk_count >= start_timeout_chunks:
                        self.error = "no-speech"
                        self.is_listening = False
                        return
            
            if self._stop_event.is_set():
                self.is_listening = False
                return
            
            if not frames or not speech_started:
                self.error = "no-speech"
                self.is_listening = False
                return
            
            self.transcript = "Processing..."
            print("🎤 Processing speech with Groq Whisper...")
            
            # Convert to WAV
            audio_data = np.concatenate(frames)
            audio_int16 = (audio_data * 32767).astype(np.int16)
            
            wav_buffer = io.BytesIO()
            with wave.open(wav_buffer, 'wb') as wf:
                wf.setnchannels(CHANNELS)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(RATE)
                wf.writeframes(audio_int16.tobytes())
            
            wav_data = wav_buffer.getvalue()

            # Primary STT: Groq Whisper
            groq_text = self._transcribe_with_groq(wav_data)
            if groq_text:
                self.transcript = groq_text
                self.is_final = True
                return

            print("🎤 Groq STT unavailable. Falling back to Google Speech API...")
            
            # Send to Google's free speech-to-text API (same as Chrome uses)
            # Note: Get your own API key from https://console.cloud.google.com/
            google_speech_key = os.environ.get("GOOGLE_SPEECH_API_KEY", "")
            url = f"http://www.google.com/speech-api/v2/recognize?output=json&lang=en-us&key={google_speech_key}"
            
            req = urllib.request.Request(
                url,
                data=wav_data,
                headers={
                    "Content-Type": f"audio/l16; rate={RATE}",
                    "User-Agent": "Mozilla/5.0"
                }
            )
            
            try:
                response = urllib.request.urlopen(req, timeout=10)
                response_text = response.read().decode("utf-8")
                
                # Google returns multiple JSON objects separated by newlines
                for line in response_text.strip().split("\n"):
                    if not line.strip():
                        continue
                    try:
                        result = json.loads(line)
                        if "result" in result and result["result"]:
                            alternatives = result["result"][0].get("alternative", [])
                            if alternatives:
                                text = alternatives[0].get("transcript", "")
                                if text:
                                    self.transcript = text
                                    self.is_final = True
                                    print(f"🎤 Backend mic result (Google API): {text}")
                                    return
                    except json.JSONDecodeError:
                        continue
                
                # If no result found, try FLAC format as fallback
                self.error = "Could not understand audio"
                self.transcript = ""
                
            except urllib.error.URLError as e:
                # Google's free API might not work, try with speech_recognition as backup
                print(f"🎤 Google API failed ({e}), trying speech_recognition FLAC method...")
                try:
                    import speech_recognition as sr
                    
                    # Create AudioData from raw audio
                    audio_sr = sr.AudioData(audio_int16.tobytes(), RATE, 2)
                    text = sr.Recognizer().recognize_google(audio_sr)
                    self.transcript = text
                    self.is_final = True
                    print(f"🎤 Backend mic result (SpeechRecognition fallback): {text}")
                except Exception as e2:
                    self.error = f"Speech recognition failed: {e2}"
                    self.transcript = ""
                    
        except ImportError as e:
            self.error = f"Missing dependency: {e}. Run: pip install sounddevice numpy"
        except OSError as e:
            self.error = f"Microphone error: {e}"
        except Exception as e:
            self.error = str(e)
            import traceback
            traceback.print_exc()
        finally:
            self.is_listening = False

speech_state = SpeechState()

# ─── API Endpoints ────────────────────────────────────────────────

@app.get("/api/health")
async def health_check():
    """Simple health check endpoint."""
    return {"status": "ok", "service": "nexusai"}


# ─── Speech Recognition Endpoints ────────────────────────────────

@app.post("/api/speech/start")
async def speech_start():
    """Start listening on the server microphone."""
    speech_state.start()
    return {"status": "listening"}

@app.get("/api/speech/status")
async def speech_status():
    """Get current speech recognition status and transcript."""
    return {
        "isListening": speech_state.is_listening,
        "transcript": speech_state.transcript,
        "isFinal": speech_state.is_final,
        "error": speech_state.error,
    }

@app.post("/api/speech/stop")
async def speech_stop():
    """Stop listening."""
    speech_state.stop()
    return {"status": "stopped"}


@app.get("/api/status", response_model=StatusResponse)
async def get_status():
    """Get the current status of the NEXUS AI backend."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")
    
    ai_enabled = assistant.ai_processor is not None and assistant.ai_processor.is_available
    tts_enabled = assistant.command_processor.tts_enabled
    
    return StatusResponse(
        status="online",
        version="2.0.0",
        personality=assistant.personality,
        ai_enabled=ai_enabled,
        tts_enabled=tts_enabled,
        uptime=time.time() - server_start_time,
        commands_processed=commands_processed,
        available_personalities=list(PERSONALITIES.keys()),
    )


@app.post("/api/command", response_model=CommandResponse)
async def process_command(req: CommandRequest):
    """Process a text command through the NEXUS AI backend."""
    global commands_processed

    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    if not req.command or not req.command.strip():
        raise HTTPException(status_code=400, detail="Command cannot be empty")

    # Optionally switch personality for this request
    if req.personality and req.personality in PERSONALITIES:
        assistant.personality = req.personality

    try:
        response = assistant.process_text_command(req.command.strip())
        commands_processed += 1

        return CommandResponse(
            response=response,
            timestamp=time.time(),
            personality=assistant.personality,
            backend_connected=True,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing command: {str(e)}")


@app.post("/api/personality", response_model=PersonalityResponse)
async def change_personality(req: PersonalityRequest):
    """Change the assistant's personality mode."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    if req.personality not in PERSONALITIES:
        return PersonalityResponse(
            success=False,
            personality=assistant.personality,
            message=f"Unknown personality '{req.personality}'. Available: {list(PERSONALITIES.keys())}",
        )

    assistant.personality = req.personality
    return PersonalityResponse(
        success=True,
        personality=req.personality,
        message=f"Personality changed to {req.personality}",
    )


@app.get("/api/commands")
async def get_available_commands():
    """Get the list of available commands."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    try:
        info = assistant.command_processor.get_available_commands()
        return {
            "openable_apps": info.get("openable_apps", []),
            "closeable_apps": info.get("closeable_apps", []),
            "basic_commands": info.get("basic_commands", []),
            "command_examples": info.get("command_examples", []),
            "categories": info.get("categories", {}),
            "ai_enabled": info.get("ai_enabled", False),
        }
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/personalities")
async def get_personalities():
    """Get all available personality modes."""
    return {
        name: {"description": p["description"]}
        for name, p in PERSONALITIES.items()
    }


@app.get("/api/context", response_model=ContextSummaryResponse)
async def get_context_summary():
    """Return local context memory status and command hints."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    turns = len(getattr(assistant.command_processor, "conversation_memory", []))
    return ContextSummaryResponse(
        turns_loaded=turns,
        export_hint="Use POST /api/context/export or command: export memory",
        import_hint="Use POST /api/context/import or command: import memory",
    )


@app.post("/api/context/export")
async def export_context(req: ContextExportRequest):
    """Export local SQLite context data to a JSON file."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    processor = assistant.command_processor
    try:
        target = Path(req.path).expanduser() if req.path else (Path("data") / "nexus_context_export.json")
        exported = processor.context_store.export_json(target)
        return {"ok": True, "path": str(exported)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Context export failed: {exc}")


@app.post("/api/context/import")
async def import_context(req: ContextImportRequest):
    """Import JSON context data into local SQLite store."""
    if assistant is None:
        raise HTTPException(status_code=503, detail="NEXUS AI not initialized")

    processor = assistant.command_processor
    try:
        source = Path(req.path).expanduser() if req.path else (Path("data") / "nexus_context_export.json")
        imported_count = processor.context_store.import_json(source, merge=req.merge)
        processor._load_persistent_context()
        return {"ok": True, "path": str(source), "imported_turns": imported_count, "merge": req.merge}
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail=f"Context file not found: {req.path}")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid JSON context file: {exc}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Context import failed: {exc}")


# ─── Startup & CLI ────────────────────────────────────────────────

def create_assistant(args) -> JarvisAssistant:
    """Create and return a NEXUS AI assistant instance."""
    ai_key = getattr(args, "ai_key", None) or os.environ.get("GROQ_API_KEY")
    use_ai = getattr(args, "use_ai", False) or bool(ai_key)

    return JarvisAssistant(
        personality=getattr(args, "personality", "friendly"),
        ai_api_key=ai_key if use_ai else None,
        enable_ai=use_ai,
    )


def main():
    global assistant, server_start_time

    parser = argparse.ArgumentParser(description="NexusAI API Server")
    parser.add_argument("--port", type=int, default=8000, help="Port to run on (default: 8000)")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)")
    parser.add_argument("--personality", default="friendly", choices=list(PERSONALITIES.keys()))
    parser.add_argument("--use-ai", action="store_true", help="Enable AI features")
    parser.add_argument("--ai-key", help="Groq API key (or set GROQ_API_KEY env var)")
    args = parser.parse_args()

    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║   🧠 NEXUS AI — API SERVER                                  ║
║   Powering the Nexus Frontend                                ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)

    # Initialize assistant
    assistant = create_assistant(args)
    server_start_time = time.time()

    print(f"\n🌐 Starting API server on http://{args.host}:{args.port}")
    print(f"📡 API docs available at http://{args.host}:{args.port}/docs")
    print(f"🔗 Connect from Nexus frontend on http://localhost:8080\n")

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")


if __name__ == "__main__":
    main()
