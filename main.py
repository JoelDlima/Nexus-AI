#!/usr/bin/env python3
"""
NexusAI — Desktop AI Voice Assistant
======================================

Professional voice assistant with AI integration, modular architecture,
and comprehensive system integration capabilities.

Author: Joel D'Lima
Version: 2.0.0
License: MIT
"""

import argparse
import os
import sys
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

_DOTENV_PATH = str(Path(__file__).parent / ".env")
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_DOTENV_PATH)
except ImportError:
    _load_local_env(_DOTENV_PATH)

# Add src directory to Python path for imports
src_path = Path(__file__).parent / "src"
sys.path.insert(0, str(src_path))

from jarvis import JarvisAssistant, PERSONALITIES


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="nexus-ai",
        description="NEXUS AI Voice Assistant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                    # Run with default settings
  %(prog)s --personality sarcastic            # Use sarcastic personality
  %(prog)s --use-ai --ai-key YOUR_API_KEY     # Enable AI with API key
  %(prog)s --text-mode                        # Text-only mode (no voice)
  %(prog)s --info                             # Show system information

Environment Variables:
  GROQ_API_KEY       Groq AI API key for enhanced natural language processing
  JARVIS_PERSONALITY Default personality (friendly, sarcastic, robotic)
        """
    )
    
    # Core options
    parser.add_argument(
        "--personality", 
        choices=list(PERSONALITIES.keys()),
        default=os.environ.get("JARVIS_PERSONALITY", "friendly"),
        help="Assistant personality mode (default: friendly)"
    )
    
    # AI options
    parser.add_argument(
        "--use-ai",
        action="store_true",
        help="Enable AI-powered natural language processing"
    )
    
    parser.add_argument(
        "--ai-key",
        help="AI API key (or set GROQ_API_KEY environment variable)"
    )
    
    # Mode options
    parser.add_argument(
        "--text-mode",
        action="store_true", 
        help="Run in text-only mode (disable voice features)"
    )
    
    parser.add_argument(
        "--info",
        action="store_true",
        help="Show system information and exit"
    )
    
    # Debug options
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 2.0.0"
    )
    
    return parser


def validate_arguments(args: argparse.Namespace) -> bool:
    """Validate command-line arguments."""
    if args.use_ai:
        # AI key is optional now because Ollama can work without API key
        api_key = args.ai_key or os.environ.get("GROQ_API_KEY")
        args.ai_key = api_key  # Can be None, which will trigger Ollama attempt
    
    return True


def print_banner():
    """Print the application banner."""
    banner = """
╔══════════════════════════════════════════════════════════════════════════════╗
║                                                                              ║
║     🤖 NEXUS AI v2.0 - Advanced Desktop AI Assistant                        ║
║                                                                              ║
║     🎯 Powered Features:                                                     ║
║     • 🧠 Natural Language AI (Groq Integration)                              ║
║     • 🖥️  System Control (Volume, Brightness, Windows)                      ║
║     • 🚀 Smart App Management (50+ Apps Ready)                               ║
║     • 🎭 Personality Modes (Professional, Friendly, Fun)                     ║
║     • 📝 Intelligent Command Recognition                                      ║
║                                                                              ║
║     💡 Try: "increase volume", "open calculator", "what's 2+2?"             ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
    """
    print(banner)
    print("🟢 System initialized • Ready for commands!")
    print("🎤 Say 'exit', 'quit', or 'bye' to stop the assistant.\n")


def show_system_info():
    """Show comprehensive system information."""
    print("🔍 Gathering system information...")
    
    try:
        # Try to create assistant instance to check capabilities
        assistant = JarvisAssistant(enable_ai=False)
        info = assistant.get_system_info()
        
        print("\n📊 System Information:")
        print("="*50)
        
        # Audio capabilities
        audio = info['audio_capabilities']
        print(f"🎵 Audio System:")
        print(f"  • Speech Recognition: {'Available' if audio['speech_recognition'] else 'Not Available'}")
        print(f"  • Text-to-Speech: {'Available' if audio['text_to_speech'] else 'Not Available'}")
        
        # AI capabilities
        ai_status = info['ai_status']
        print(f"\n🤖 AI Integration:")
        print(f"  • Status: {'Available' if ai_status['available'] else 'Not Available'}")
        if ai_status['available']:
            print(f"  • Service: {ai_status['service']}")
            print(f"  • Model: {ai_status['model']}")
        
        # Available commands
        commands = info['available_commands']
        print(f"\n📋 Available Commands:")
        print(f"  • Openable Apps: {len(commands['openable_apps'])} applications")
        print(f"  • Closeable Apps: {len(commands['closeable_apps'])} applications") 
        print(f"  • Basic Commands: {len(commands['basic_commands'])} commands")
        
        # Personalities
        print(f"\n🎭 Available Personalities:")
        for name, config in PERSONALITIES.items():
            print(f"  • {name.title()}: {config['description']}")
        
    except Exception as e:
        print(f"❌ Error gathering system info: {e}")


def main():
    """Main application entry point."""
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Show banner
    print_banner()
    
    # Handle info request
    if args.info:
        show_system_info()
        return
    
    # Validate arguments
    if not validate_arguments(args):
        sys.exit(1)
    
    # Configure verbosity
    if args.verbose:
        print("🔧 Verbose mode enabled")
        os.environ['JARVIS_VERBOSE'] = '1'
    
    try:
        # Create assistant instance
        assistant = JarvisAssistant(
            personality=args.personality,
            ai_api_key=args.ai_key if args.use_ai else None,
            enable_ai=args.use_ai
        )
        
        # Text mode check
        if args.text_mode:
            print("📝 Text-only mode - voice features disabled")
            print("Type 'help' for commands or 'exit' to quit.\n")
            
            # Simple text interaction loop
            while True:
                try:
                    user_input = input("👤 You: ").strip()
                    if not user_input:
                        continue
                    
                    if user_input.lower() in ['exit', 'quit', 'stop']:
                        print("👋 Goodbye!")
                        break
                    
                    response = assistant.process_text_command(user_input)
                    print(f"🤖 NEXUS AI: {response}\n")
                    
                except (EOFError, KeyboardInterrupt):
                    print("\n👋 Goodbye!")
                    break
        else:
            # Start interactive voice session
            assistant.start_interactive_session()
    
    except KeyboardInterrupt:
        print("\n👋 Session terminated by user")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
