"""
NEXUS AI Integration Module
===========================

Handles integration with Groq AI for ultra-fast natural language processing.
Uses Groq's LLaMA/Mixtral models via the OpenAI-compatible API.
"""

from typing import Optional, List
import json
import logging
import os

try:
    from groq import Groq
except ImportError:
    Groq = None

from .ai_security import security_manager
from .intent_planner import IntentPlan


# Default model — fast and capable
DEFAULT_MODEL = "llama-3.3-70b-versatile"


class AIProcessor:
    """Handles AI-powered natural language processing via Groq."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        self.client = None
        self.model_name = DEFAULT_MODEL
        self.is_available = False
        self.personality = "friendly"
        
        if Groq and self.api_key:
            try:
                self.client = Groq(api_key=self.api_key)
                # Quick validation — make a lightweight call
                self.client.chat.completions.create(
                    model=self.model_name,
                    messages=[{"role": "user", "content": "hi"}],
                    max_tokens=5,
                )
                self.is_available = True
                print(f"🤖 AI Assistant: Groq ({self.model_name}) active")
            except Exception as e:
                print(f"⚠️ AI Assistant: Groq setup failed - {e}")
        else:
            if not Groq:
                print("ℹ️ AI Assistant: groq package not installed (pip install groq)")
            else:
                print("ℹ️ AI Assistant: Running in basic mode (no GROQ_API_KEY)")
    
    def _chat(self, messages: list, max_tokens: int = 256) -> Optional[str]:
        """Send a chat completion request to Groq."""
        if not self.is_available or not self.client:
            return None
        try:
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.4,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"🤖 Groq API error: {e}")
            return None

    def interpret_command(
        self, 
        user_input: str, 
        available_apps: List[str], 
        closeable_apps: List[str],
        context: str = "",
    ) -> Optional[str]:
        """
        Interpret natural language input using AI.
        
        Args:
            user_input: Raw user input
            available_apps: List of apps that can be opened
            closeable_apps: List of apps that can be closed
            
        Returns:
            Standardized command string or None if interpretation fails
        """
        if not self.is_available:
            return None
        
        try:
            # Security check for command interpretation
            clean_input, is_safe, warning = security_manager.sanitize_input(user_input)
            if not is_safe:
                print(f"🛡️ Command blocked: {warning}")
                return None
            
            system_prompt = self._create_interpretation_prompt(
                available_apps, closeable_apps
            )
            
            messages = [
                {"role": "system", "content": system_prompt},
            ]
            if context:
                messages.append({
                    "role": "system",
                    "content": f"Recent context (use only if relevant):\n{context}",
                })
            messages.append({"role": "user", "content": clean_input})
            
            interpreted = self._chat(messages, max_tokens=60)
            if interpreted:
                interpreted = interpreted.strip().lower()
                # Strip any surrounding quotes the model may add
                interpreted = interpreted.strip('"').strip("'")
                print(f"🤖 AI interpreted: '{clean_input}' → '{interpreted}'")
                return interpreted
            return None
            
        except Exception as e:
            print(f"🤖 AI interpretation error: {e}")
            return None

    def create_intent_plan(
        self,
        user_input: str,
        available_apps: List[str],
        closeable_apps: List[str],
        context: str = "",
    ) -> Optional[IntentPlan]:
        """Create a structured intent plan in JSON for safer orchestration."""
        if not self.is_available:
            return None

        clean_input, is_safe, warning = security_manager.sanitize_input(user_input)
        if not is_safe:
            print(f"🛡️ Intent plan blocked: {warning}")
            return None

        system_prompt = (
            "You are an intent planner for a desktop assistant. "
            "Return JSON only with keys: intent_type, normalized_command, confidence, risky, "
            "target_app, payload, platform, user_facing_reason. "
            "intent_type must be one of: system_command, write_request, play_media, chat, unknown. "
            "confidence is a number from 0.0 to 1.0. "
            "normalized_command must be a short executable command for system_command intents. "
            "If write_request: payload should contain the writing task, target_app if provided. "
            "If play_media: payload should contain media query and platform should be youtube or spotify."
        )

        messages = [{"role": "system", "content": system_prompt}]
        if context:
            messages.append(
                {
                    "role": "system",
                    "content": f"Recent context (use only if relevant):\n{context}",
                }
            )
        messages.append(
            {
                "role": "user",
                "content": (
                    f"User input: {clean_input}\n"
                    f"Openable apps: {', '.join(available_apps)}\n"
                    f"Closeable apps: {', '.join(closeable_apps)}"
                ),
            }
        )

        raw = self._chat(messages, max_tokens=220)
        if not raw:
            return None

        parsed = self._extract_json(raw)
        if not parsed:
            return None

        try:
            confidence = float(parsed.get("confidence", 0.0))
        except Exception:
            confidence = 0.0

        return IntentPlan(
            intent_type=str(parsed.get("intent_type", "unknown")).strip().lower(),
            normalized_command=str(parsed.get("normalized_command", "")).strip().lower(),
            confidence=max(0.0, min(confidence, 1.0)),
            risky=bool(parsed.get("risky", False)),
            target_app=self._optional_str(parsed.get("target_app")),
            payload=self._optional_str(parsed.get("payload")),
            platform=self._optional_str(parsed.get("platform")),
            user_facing_reason=str(parsed.get("user_facing_reason", "")).strip(),
        )

    def _extract_json(self, raw_text: str) -> Optional[dict]:
        """Extract the first valid JSON object from model output."""
        text = raw_text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()

        try:
            return json.loads(text)
        except Exception:
            pass

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            return None

        try:
            return json.loads(text[start : end + 1])
        except Exception:
            return None

    def _optional_str(self, value: object) -> Optional[str]:
        """Return normalized optional string value."""
        if value is None:
            return None
        text = str(value).strip()
        return text or None
    
    def _create_interpretation_prompt(
        self, 
        available_apps: List[str], 
        closeable_apps: List[str]
    ) -> str:
        """Create a system prompt for command interpretation."""
        
        return f"""You are a command interpreter for the NEXUS AI voice assistant. Convert natural language requests into standardized commands.

AVAILABLE COMMANDS:

OPEN APPLICATIONS (respond with "open [app_name]"):
{', '.join(available_apps)}

CLOSE APPLICATIONS (respond with "close [app_name]"):
{', '.join(closeable_apps)}

OTHER COMMANDS:
- Time queries: "what's the time" or "tell me the time"
- Date queries: "what's the date" or "tell me the date"
- Web browsing: "open youtube" or "open google"
- Web search: "search for [query]"
- Entertainment: "tell me a joke"
- Exit: "stop" or "exit" or "quit"

SYSTEM CONTROLS (respond with exact command - DO NOT interpret as app opening):
- Volume: "volume up", "volume down", "set volume to [number]", "mute", "unmute"
- Brightness: "brightness up", "brightness down", "set brightness to [number]"
- NEVER respond with "open settings" for brightness/volume commands

INSTRUCTIONS:
1. Respond with only the standardized command text, no explanation
2. Prefer the closest matching app name from the lists above
3. For opening apps: "open [exact_app_name]"
4. For closing apps: "close [exact_app_name]"
5. If no exact match exists, infer the safest likely intent
6. Keep wording compact and deterministic
7. For identity/capability/help questions (who are you, what can you do, what can you help me with), respond with exactly: help

EXAMPLES:
- "launch the calculator app" → open calculator
- "start notepad please" → open notepad
- "close calculator" → close calculator
- "what time is it?" → what's the time
- "search for Python tutorials" → search for python tutorials
- "turn the volume up" → volume up
- "set brightness to 50" → set brightness to 50
- "make it brighter" → brightness up
- "what can u help me with" → help
- "who are you" → help"""
     
    def get_status(self) -> dict:
        """Get AI processor status."""
        return {
            'available': self.is_available,
            'service': f'Groq ({self.model_name})' if self.is_available else 'None',
            'model': self.model_name if self.is_available else None,
            'type': 'Groq'
        }
    
    def set_personality(self, personality: str) -> bool:
        """
        Set AI personality mode.
        
        Args:
            personality: Personality mode (friendly, sarcastic, robotic)
            
        Returns:
            True if personality was set successfully
        """
        self.personality = personality
        print(f"🎭 Groq personality set to: {personality.title()}")
        return True
    
    def generate_response(self, prompt: str, context: str = "", user_id: str = "default") -> Optional[str]:
        """
        Generate a creative response using AI with security protection.
        
        Args:
            prompt: Input prompt
            context: Additional context
            user_id: User identifier for rate limiting
            
        Returns:
            Generated response or None if unavailable/blocked
        """
        if not self.is_available:
            return None
        
        try:
            # Step 1: Check rate limits
            rate_ok, rate_msg = security_manager.check_rate_limit(user_id)
            if not rate_ok:
                return f"🛡️ {rate_msg}"
            
            # Step 2: Check daily cost limits
            cost_ok, cost_msg = security_manager.check_daily_cost_limit()
            if not cost_ok:
                return f"💰 {cost_msg}"
            
            # Step 3: Sanitize input
            clean_prompt, is_safe, warning = security_manager.sanitize_input(prompt)
            if not is_safe:
                return f"🚫 Security Warning: {warning}"
            
            # Step 4: Create secure prompt
            personality = getattr(self, 'personality', 'friendly')
            secure_prompt = security_manager.create_secure_prompt(clean_prompt, personality)
            
            # Step 5: Log request for tracking
            estimated_tokens = len(secure_prompt.split()) + 50
            security_manager.log_request(user_id, estimated_tokens)
            
            # Step 6: Generate response via Groq
            messages = [
                {"role": "system", "content": context or "You're a voice assistant. Keep responses brief and helpful."},
                {"role": "user", "content": secure_prompt},
            ]
            
            result = self._chat(messages, max_tokens=512)
            return result or "I'm having trouble processing that request right now. Please try again."
            
        except Exception as e:
            print(f"🤖 AI response generation error: {e}")
            return "I'm having trouble processing that request right now. Please try again."
