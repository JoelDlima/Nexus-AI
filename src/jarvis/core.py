"""
NEXUS AI Core Assistant Module
==============================

Main assistant class that orchestrates all components.
"""

import time
from typing import Optional

from .audio import AudioSystem
from .ai_processor import AIProcessor
from .command_processor import CommandProcessor
from .config import DEFAULT_PERSONALITY, DEFAULT_TIMEOUT


class JarvisAssistant:
    """Main NEXUS AI assistant class."""
    
    def __init__(
        self, 
        personality: str = DEFAULT_PERSONALITY,
        ai_api_key: Optional[str] = None,
        enable_ai: bool = True
    ):
        """
        Initialize the NEXUS AI assistant.
        
        Args:
            personality: Assistant personality mode
            ai_api_key: API key for AI services
            enable_ai: Whether to enable AI features
        """
        self.personality = personality
        
        # Initialize components
        print("🚀 Initializing NEXUS AI Assistant...")
        
        self.audio_system = AudioSystem()
        print(f"🎵 Audio System: {'Ready' if self.audio_system.is_speech_available() else 'Limited (text-only)'}")
        
        self.ai_processor = None
        if enable_ai:
            # Use Groq AI (primary)
            if ai_api_key:
                print("🤖 Connecting to Groq AI...")
                groq_processor = AIProcessor(ai_api_key)
                if groq_processor.is_available:
                    self.ai_processor = groq_processor
                    self.ai_processor.set_personality(personality)
                    print("✅ Groq AI connected successfully!")
                else:
                    print("❌ Groq AI connection failed.")
            else:
                print("❌ No Groq API key provided. AI features disabled.")
            
            # Ollama fallback (commented for later use)
            # print("🤖 Attempting to connect to local AI (Ollama)...")
            # ollama_processor = OllamaAIProcessor("gemma3:latest")
            # if ollama_processor.is_available:
            #     self.ai_processor = ollama_processor
            #     self.ai_processor.set_personality(personality)
            #     print("✅ Local AI (Ollama) connected successfully!")
            # else:
            #     print("❌ Local AI (Ollama) not available.")
        
        self.command_processor = CommandProcessor(self.ai_processor)
        
        # System status
        self._print_system_status()
        
        print("✅ NEXUS AI is ready!")
    
    def _print_system_status(self) -> None:
        """Print system capability status."""
        print("\n📊 System Capabilities:")
        print(f"  • Speech Recognition: {'✅' if self.audio_system.is_speech_available() else '❌'}")
        print("  • Text-to-Speech: ❌ (disabled)")
        
        if self.ai_processor:
            ai_status = self.ai_processor.get_status()
            ai_type = ai_status.get('type', 'Unknown AI')
            service = ai_status.get('service', ai_type)
            print(f"  • AI Assistant: {'✅ ' + service if ai_status['available'] else '❌'}")
            
            if hasattr(self.ai_processor, 'model_name'):
                print(f"    Model: {self.ai_processor.model_name}")
        else:
            print("  • AI Assistant: ❌ (disabled)")
        
        print(f"  • Personality: {self.personality.title()}")
        print()
    
    def start_interactive_session(self) -> None:
        """Start an interactive voice session."""
        print("🎤 Starting interactive session...")
        print("💡 Say 'help' to see available commands or 'stop' to exit.")
        print()
        
        # Welcome message
        welcome_msg = "Hello! I'm NEXUS AI, your AI assistant. How can I help you today?"
        self.audio_system.speak(welcome_msg, self.personality)
        
        try:
            self._main_loop()
        except KeyboardInterrupt:
            print("\n👋 Session interrupted by user")
            self._goodbye()
    
    def _main_loop(self) -> None:
        """Main interaction loop."""
        while True:
            # Listen for user input
            user_input = self.audio_system.listen_once(DEFAULT_TIMEOUT)
            
            if user_input is None:
                # No input received, continue listening
                time.sleep(0.5)
                continue
            
            # Process command
            response = self.command_processor.process_command(
                user_input, 
                use_ai=bool(self.ai_processor)
            )
            
            # Skip personality formatting for system control responses
            use_personality = not self._is_system_response(response)
            
            # Speak response (now just prints since TTS is disabled)
            self.audio_system.speak(response, self.personality if use_personality else None)
            
            # Check for exit conditions
            if any(word in response.lower() for word in ['goodbye', 'stopping', 'exiting']):
                break
            
            # Brief pause between interactions
            time.sleep(0.3)
    
    def _is_system_response(self, response: str) -> bool:
        """Check if response is from a system command (no personality needed)."""
        system_indicators = [
            "🔊", "🌞", "🪟", "🔒", 
            "Volume", "Brightness", "windows", "locked",
            "Minimized", "Maximized", "desktop"
        ]
        return any(indicator in response for indicator in system_indicators)
    
    def _goodbye(self) -> None:
        """Handle session termination."""
        goodbye_msg = "Goodbye! Thanks for using NEXUS AI."
        self.audio_system.speak(goodbye_msg, self.personality)
        print("🔌 NEXUS AI session ended.")
    
    def process_text_command(self, command: str) -> str:
        """
        Process a text command (for testing/debugging).
        
        Args:
            command: Text command to process
            
        Returns:
            Response string with appropriate formatting
        """
        response = self.command_processor.process_command(
            command, 
            use_ai=bool(self.ai_processor)
        )
        
        # Apply personality formatting unless it's a system response
        use_personality = not self._is_system_response(response)
        
        if use_personality:
            return response
        return response
    
    def get_system_info(self) -> dict:
        """Get comprehensive system information."""
        return {
            'personality': self.personality,
            'audio_capabilities': {
                'speech_recognition': self.audio_system.is_speech_available(),
                'text_to_speech': self.audio_system.is_tts_available()
            },
            'ai_status': self.ai_processor.get_status() if self.ai_processor else {'available': False},
            'available_commands': self.command_processor.get_available_commands()
        }
    
    def change_personality(self, new_personality: str) -> bool:
        """
        Change the assistant's personality.
        
        Args:
            new_personality: New personality to use
            
        Returns:
            True if personality was changed successfully
        """
        from .config import PERSONALITIES
        
        if new_personality not in PERSONALITIES:
            return False
        
        self.personality = new_personality
        print(f"🎭 Personality changed to: {new_personality.title()}")
        return True
