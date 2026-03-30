"""
NEXUS AI Voice Assistant
========================

A professional, modular voice assistant with AI integration.

Main Components:
- Core: Main assistant orchestration
- Audio: Speech recognition and text-to-speech
- AI Processor: Natural language processing with Groq
- Command Processor: Command routing and handling
- System Actions: Application launching and management
- Config: Configuration and constants

Example Usage:
    from jarvis import JarvisAssistant
    
    assistant = JarvisAssistant(
        personality="friendly",
        ai_api_key="your_api_key_here",
        enable_ai=True
    )
    
    assistant.start_interactive_session()
"""

from .core import JarvisAssistant
from .config import PERSONALITIES, DEFAULT_PERSONALITY
from .audio import AudioSystem
from .ai_processor import AIProcessor
from .command_processor import CommandProcessor
from .system_actions import SystemActions

__version__ = "2.0.0"
__author__ = "NEXUS AI Development Team"
__description__ = "Professional AI Voice Assistant"

# Convenience imports for easy access
__all__ = [
    "JarvisAssistant",
    "AudioSystem", 
    "AIProcessor",
    "CommandProcessor",
    "SystemActions",
    "PERSONALITIES",
    "DEFAULT_PERSONALITY"
]
