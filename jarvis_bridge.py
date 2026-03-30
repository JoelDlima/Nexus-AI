"""
NEXUS AI GUI Bridge Module
==========================

This module provides a bridge between the GUI and the core NEXUS AI functionality,
handling imports and providing fallbacks gracefully.
"""

import sys
import os
import traceback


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

_DOTENV_PATH = os.path.join(os.path.dirname(__file__), '.env')
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_DOTENV_PATH)
except ImportError:
    _load_local_env(_DOTENV_PATH)

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

class JarvisGUIBridge:
    """Bridge class that handles core integration with fallbacks"""
    
    def __init__(self):
        self.jarvis_available = False
        self.jarvis_instance = None
        self.personalities = {}
        self.initialize_jarvis()
    
    def initialize_jarvis(self):
        """Initialize NEXUS AI core with proper error handling"""
        try:
            # Try to import the actual NEXUS AI core
            from jarvis.core import JarvisAssistant
            from jarvis.config import PERSONALITIES
            
            # Initialize with your Groq API key
            api_key = os.environ.get("GROQ_API_KEY", "")  # Set GROQ_API_KEY env var
            self.jarvis_instance = JarvisAssistant(
                personality="friendly",
                ai_api_key=api_key if api_key else None,
                enable_ai=bool(api_key)
            )
            self.personalities = PERSONALITIES
            self.jarvis_available = True
            
            print("✅ NEXUS AI core successfully integrated!")
            print(f"✅ Available personalities: {list(PERSONALITIES.keys())}")
            
            # Test basic functionality
            test_response = self.jarvis_instance.process_text_command("hello")
            print(f"✅ Test command successful: {test_response[:50]}...")
            
        except ImportError as e:
            print(f"⚠️  Core import failed: {e}")
            self._setup_fallback_mode()
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            print(f"📋 Traceback: {traceback.format_exc()}")
            self._setup_fallback_mode()
    
    def _setup_fallback_mode(self):
        """Setup fallback functionality when core isn't available"""
        print("🔄 Setting up fallback mode...")
        
        self.personalities = {
            "professional": "Professional and efficient assistant",
            "friendly": "Warm and conversational helper", 
            "sarcastic": "Witty and slightly sarcastic AI"
        }
        
        # Create a mock NEXUS AI instance
        class FallbackNexusAI:
            def __init__(self):
                self.personality = "professional"
                self.command_count = 0
            
            def process_text_command(self, command):
                self.command_count += 1
                responses = [
                    f"🤖 Fallback mode: I heard '{command}' - Core integration pending",
                    f"📋 Command #{self.command_count}: Working on '{command}' with fallback system",
                    f"⚡ Processing '{command}' in GUI mode (full functionality coming soon)",
                    f"🎯 Acknowledged: '{command}' - Desktop version will handle this perfectly"
                ]
                return responses[self.command_count % len(responses)]
            
            def set_personality(self, personality):
                self.personality = personality
                return f"Personality changed to {personality} (fallback mode)"
        
        self.jarvis_instance = FallbackNexusAI()
        print("✅ Fallback mode ready - GUI will work with limited functionality")
    
    def process_command(self, command):
        """Process a command through NEXUS AI core or fallback"""
        if not command.strip():
            return "Please enter a command."
        
        try:
            response = self.jarvis_instance.process_text_command(command)
            return response
        except Exception as e:
            return f"Error processing command: {str(e)}"
    
    def set_personality(self, personality):
        """Set the personality mode"""
        if personality not in self.personalities:
            return f"Unknown personality: {personality}"
        
        try:
            if hasattr(self.jarvis_instance, 'set_personality'):
                result = self.jarvis_instance.set_personality(personality)
                return result if result else f"Personality set to {personality}"
            else:
                self.jarvis_instance.personality = personality
                return f"Personality set to {personality}"
        except Exception as e:
            return f"Error setting personality: {str(e)}"
    
    def get_status(self):
        """Get current system status"""
        status = {
            'core_available': self.jarvis_available,
            'personalities': list(self.personalities.keys()),
            'current_personality': getattr(self.jarvis_instance, 'personality', 'unknown'),
            'commands_processed': getattr(self.jarvis_instance, 'command_count', 0)
        }
        return status
    
    def get_available_commands(self):
        """Get list of available commands (for help system)"""
        if self.jarvis_available:
            # Try to get actual command list from core
            try:
                # This would be implemented based on your core structure
                return ["open [app]", "close [app]", "search [query]", "weather", "time", "date"]
            except:
                pass
        
        # Fallback command list
        return [
            "hello / hi - Greet NEXUS AI",
            "time - Get current time", 
            "date - Get current date",
            "help - Show available commands",
            "test - Test system functionality"
        ]

# Global bridge instance
jarvis_bridge = JarvisGUIBridge()
