import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import queue
import sys
import os
from datetime import datetime
import json
import time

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
        # Keep startup resilient if env parsing fails.
        pass

_DOTENV_PATH = os.path.join(os.path.dirname(__file__), '.env')
try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=_DOTENV_PATH)
except ImportError:
    _load_local_env(_DOTENV_PATH)

# Add the src directory to Python path for direct Jarvis access
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Import the complete Jarvis system (same as terminal)
from jarvis.core import JarvisAssistant
from jarvis.config import PERSONALITIES
from jarvis.command_processor import CommandProcessor
from jarvis.system_actions import SystemActions

# Import our bridge module and tray manager
from jarvis_bridge import jarvis_bridge
from tray_manager import JarvisTrayManager

class JarvisGUI:
    def __init__(self, root):
        self.root = root
        self.settings_file = os.path.join(os.path.dirname(__file__), 'jarvis_gui_settings.json')
        self.setup_window()
        self.setup_styles()
        self.create_widgets()
        self.setup_jarvis()
        
        # Load saved settings
        self.settings = self.load_settings()
        
        # Setup system tray integration
        self.tray_manager = JarvisTrayManager(self)
        self.tray_manager.start_tray()
        
        # Security: Rate limiting for API calls
        self.last_command_time = 0
        self.min_command_interval = 1.0  # 1 second between commands

        # Apply loaded runtime settings
        self.min_command_interval = max(0.2, 60.0 / max(self.settings.get('rate_limit', 60), 1))
        if self.settings.get('tts_enabled', False) and hasattr(self, 'jarvis_core') and self.jarvis_core:
            self.jarvis_core.command_processor.tts_enabled = True
        if hasattr(self, 'jarvis_core') and self.jarvis_core:
            self.jarvis_core.command_processor.set_safe_mode(self.settings.get('safe_mode', True))

        if not os.path.exists(self.settings_file):
            self.show_notification(
                "Welcome",
                "First run detected. Open Settings to configure personality, voice, and safety options."
            )
        
        # Command queue for thread safety
        self.command_queue = queue.Queue()
        self.response_queue = queue.Queue()
        self.setup_command_processing()

        # Launch onboarding only on first run or when explicitly incomplete
        if not self.settings.get('onboarding_completed', False):
            self.root.after(600, self.show_onboarding_wizard)
        
    def setup_window(self):
        """Configure main window"""
        self.root.title("NEXUS AI - Assistant")
        self.root.geometry("800x600")
        self.root.configure(bg='#1e1e1e')
        
        # Icon (create a simple one for now)
        self.root.iconbitmap(default=self.create_app_icon())
        
        # Center the window
        self.center_window()
        
        # Handle window closing and minimize to tray
        self.root.protocol("WM_DELETE_WINDOW", self.on_window_close)
        
        # Bind minimize event
        self.root.bind('<Unmap>', self.on_window_minimize)
        
    def setup_styles(self):
        """Configure modern dark theme styles"""
        self.style = ttk.Style()
        self.style.theme_use('clam')
        
        # Configure colors for dark theme
        self.style.configure('Dark.TFrame', background='#1e1e1e')
        self.style.configure('Dark.TLabel', background='#1e1e1e', foreground='#ffffff')
        self.style.configure('Dark.TButton', 
                           background='#0078d4', 
                           foreground='white',
                           borderwidth=0,
                           focuscolor='none')
        self.style.map('Dark.TButton',
                      background=[('active', '#106ebe')])
        
    def create_widgets(self):
        """Create and layout all GUI widgets"""
        main_frame = ttk.Frame(self.root, style='Dark.TFrame')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Header with logo and title
        self.create_header(main_frame)
        
        # Status indicator
        self.create_status_section(main_frame)
        
        # Main voice button
        self.create_voice_button(main_frame)
        
        # Response area
        self.create_response_area(main_frame)
        
        # Command history
        self.create_history_section(main_frame)
        
        # Settings and personality
        self.create_settings_section(main_frame)
        
    def create_header(self, parent):
        """Create header with logo and title"""
        header_frame = ttk.Frame(parent, style='Dark.TFrame')
        header_frame.pack(fill=tk.X, pady=(0, 20))
        
        # Logo placeholder (you can add an actual image later)
        logo_label = ttk.Label(header_frame, text="🤖", font=('Arial', 24), 
                              style='Dark.TLabel')
        logo_label.pack(side=tk.LEFT)
        
        # Title and subtitle
        title_frame = ttk.Frame(header_frame, style='Dark.TFrame')
        title_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(10, 0))
        
        title_label = ttk.Label(title_frame, text="NEXUS AI", 
                               font=('Arial', 18, 'bold'), style='Dark.TLabel')
        title_label.pack(anchor=tk.W)
        
        subtitle_label = ttk.Label(title_frame, text="Your AI Desktop Assistant", 
                                  font=('Arial', 10), style='Dark.TLabel')
        subtitle_label.pack(anchor=tk.W)
        
    def create_status_section(self, parent):
        """Create status indicator section"""
        status_frame = ttk.Frame(parent, style='Dark.TFrame')
        status_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.status_label = ttk.Label(status_frame, text="● Ready", 
                                     font=('Arial', 10), style='Dark.TLabel')
        self.status_label.pack(side=tk.LEFT)
        
        # Microphone level indicator (placeholder)
        self.mic_level = tk.Canvas(status_frame, width=100, height=10, 
                                  bg='#1e1e1e', highlightthickness=0)
        self.mic_level.pack(side=tk.RIGHT)
        
    def create_voice_button(self, parent):
        """Create main voice activation button"""
        button_frame = ttk.Frame(parent, style='Dark.TFrame')
        button_frame.pack(fill=tk.X, pady=20)
        
        self.voice_button = tk.Button(button_frame, 
                                     text="🎤 Click to Speak",
                                     font=('Arial', 16, 'bold'),
                                     bg='#0078d4',
                                     fg='white',
                                     relief='flat',
                                     padx=40,
                                     pady=20,
                                     command=self.on_voice_click)
        self.voice_button.pack()
        
        # Alternative text input
        text_frame = ttk.Frame(button_frame, style='Dark.TFrame')
        text_frame.pack(fill=tk.X, pady=(10, 0))
        
        self.text_entry = tk.Entry(text_frame, font=('Arial', 12),
                                  bg='#333333', fg='white', 
                                  insertbackground='white',
                                  relief='flat', bd=5)
        self.text_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))
        self.text_entry.bind('<Return>', self.on_text_submit)
        
        send_btn = ttk.Button(text_frame, text="Send", style='Dark.TButton',
                             command=self.on_text_submit)
        send_btn.pack(side=tk.RIGHT)

        # Quick action controls for risky-plan confirmation flow
        action_frame = ttk.Frame(button_frame, style='Dark.TFrame')
        action_frame.pack(fill=tk.X, pady=(8, 0))

        confirm_btn = ttk.Button(action_frame, text="Confirm", style='Dark.TButton',
                     command=self.on_confirm_click)
        confirm_btn.pack(side=tk.LEFT)

        cancel_btn = ttk.Button(action_frame, text="Cancel", style='Dark.TButton',
                    command=self.on_cancel_click)
        cancel_btn.pack(side=tk.LEFT, padx=(10, 0))
        
    def create_response_area(self, parent):
        """Create response display area"""
        response_frame = ttk.Frame(parent, style='Dark.TFrame')
        response_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        ttk.Label(response_frame, text="Response:", style='Dark.TLabel').pack(anchor=tk.W)
        
        self.response_text = scrolledtext.ScrolledText(response_frame,
                                                      font=('Arial', 11),
                                                      bg='#2d2d2d',
                                                      fg='white',
                                                      insertbackground='white',
                                                      wrap=tk.WORD,
                                                      height=8)
        self.response_text.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
    def create_history_section(self, parent):
        """Create command history section"""
        history_frame = ttk.Frame(parent, style='Dark.TFrame')
        history_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(history_frame, text="Recent Commands:", style='Dark.TLabel').pack(anchor=tk.W)
        
        self.history_listbox = tk.Listbox(history_frame, height=4,
                                         bg='#2d2d2d', fg='white',
                                         selectbackground='#0078d4')
        self.history_listbox.pack(fill=tk.X, pady=(5, 0))
        
    def create_settings_section(self, parent):
        """Create settings and personality selection"""
        settings_frame = ttk.Frame(parent, style='Dark.TFrame')
        settings_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Personality selection
        personality_frame = ttk.Frame(settings_frame, style='Dark.TFrame')
        personality_frame.pack(side=tk.LEFT)
        
        ttk.Label(personality_frame, text="Personality:", style='Dark.TLabel').pack(anchor=tk.W)
        
        self.personality_var = tk.StringVar(value="professional")
        personality_combo = ttk.Combobox(personality_frame, 
                                        textvariable=self.personality_var,
                                        values=list(jarvis_bridge.personalities.keys()),
                                        state="readonly")
        personality_combo.pack(pady=(5, 0))
        personality_combo.bind('<<ComboboxSelected>>', self.on_personality_change)
        
        # Settings and help buttons
        settings_btn = ttk.Button(settings_frame, text="⚙ Settings", 
                                 style='Dark.TButton',
                                 command=self.show_settings)
        settings_btn.pack(side=tk.RIGHT, padx=(0, 10))
        
        help_btn = ttk.Button(settings_frame, text="? Help", 
                             style='Dark.TButton',
                             command=self.show_help)
        help_btn.pack(side=tk.RIGHT)

        palette_btn = ttk.Button(settings_frame, text="⌘ Commands",
                    style='Dark.TButton',
                    command=self.show_command_palette)
        palette_btn.pack(side=tk.RIGHT, padx=(0, 10))
        
    def setup_jarvis(self):
        """Initialize NEXUS AI core with Groq AI"""
        try:
            # Uses GROQ_API_KEY from environment; leave empty to run without AI.
            api_key = os.environ.get("GROQ_API_KEY", "")
            
            # Initialize the complete NEXUS AI core system with Groq
            print("🚀 Initializing Direct NEXUS AI Core with Groq AI...")
            self.jarvis_core = JarvisAssistant(
                personality="friendly",
                ai_api_key=api_key if api_key else None,
                enable_ai=bool(api_key)
            )
            
            # Also initialize the bridge for compatibility
            status = jarvis_bridge.get_status()
            
            if status['core_available']:
                self.update_status("● Ready - Full NEXUS AI core loaded (Direct + Bridge)")
                print("✅ Both direct core and bridge initialized successfully")
            else:
                self.update_status("● Ready - Direct core only (bridge fallback)")
                print("✅ Direct core initialized, bridge in fallback mode")
            
            print(f"✅ Available personalities: {list(PERSONALITIES.keys())}")
            
            # Set default personality
            self.current_personality = "friendly"
            
        except Exception as e:
            self.update_status(f"● Error - {str(e)}")
            print(f"❌ NEXUS AI initialization error: {e}")
            # Try bridge fallback
            try:
                status = jarvis_bridge.get_status()
                self.jarvis_core = None
                self.update_status("● Ready - Bridge fallback mode only")
                print("⚠️ Using bridge fallback mode")
            except:
                messagebox.showerror("Initialization Error", 
                                   f"Failed to initialize NEXUS AI: {str(e)}")
                self.jarvis_core = None
        
    def setup_command_processing(self):
        """Setup threaded command processing"""
        self.processing_thread = threading.Thread(target=self.process_commands, daemon=True)
        self.processing_thread.start()
        
        # Check for responses periodically
        self.check_responses()
        
    def process_commands(self):
        """Process commands in background thread using direct NEXUS AI core"""
        while True:
            try:
                command = self.command_queue.get(timeout=1)
                if command is None:  # Shutdown signal
                    break
                    
                # Security: Rate limiting
                current_time = time.time()
                if current_time - self.last_command_time < self.min_command_interval:
                    self.response_queue.put({
                        'error': 'Rate limit exceeded. Please wait a moment.',
                        'command': command
                    })
                    continue
                    
                self.last_command_time = current_time
                
                # Process command using EXACT same method as terminal version
                if self.jarvis_core:
                    print(f"🔄 Processing command via direct core (terminal method): {command}")
                    # Use the EXACT same method as terminal: process_text_command
                    response = self.jarvis_core.process_text_command(command)
                    print(f"✅ Direct core response: {response[:100]}...")
                else:
                    # Fallback to bridge
                    print(f"🔄 Processing command via bridge fallback: {command}")
                    response = jarvis_bridge.process_command(command)
                    print(f"✅ Bridge response: {response[:100]}...")
                
                self.response_queue.put({
                    'response': response,
                    'command': command
                })
                
            except queue.Empty:
                continue
            except Exception as e:
                print(f"❌ Command processing error: {e}")
                self.response_queue.put({
                    'error': str(e),
                    'command': command if 'command' in locals() else 'Unknown'
                })
                
    def check_responses(self):
        """Check for responses from background thread"""
        try:
            while True:
                response_data = self.response_queue.get_nowait()
                if 'error' in response_data:
                    self.display_error(response_data['error'])
                else:
                    self.display_response(response_data['response'], response_data['command'])
        except queue.Empty:
            pass
        finally:
            # Schedule next check
            self.root.after(100, self.check_responses)
            
    def on_voice_click(self):
        """Handle voice button click"""
        if hasattr(jarvis_bridge, 'jarvis_instance') and jarvis_bridge.jarvis_available:
            # Check if audio system has speech recognition
            audio_system = jarvis_bridge.jarvis_instance.audio_system
            if not hasattr(audio_system, 'recognizer') or audio_system.recognizer is None:
                self.show_notification("Voice Recognition", 
                                     "Speech recognition not available. Install speech_recognition and pyaudio packages.")
                self.text_entry.focus_set()
                return
            
            self.voice_button.config(text="🎤 Listening...", bg='#dc3545')
            self.update_status("● Listening for voice input...")
            
            # Start voice recognition in thread
            threading.Thread(target=self.process_voice_input, daemon=True).start()
        else:
            self.show_notification("Voice Recognition", "Core not available - using text input")
            self.text_entry.focus_set()
            
    def process_voice_input(self):
        """Process voice input in background using direct NEXUS AI core"""
        try:
            # Use the direct NEXUS AI core audio system (same as terminal)
            if self.jarvis_core and hasattr(self.jarvis_core, 'audio_system'):
                audio_system = self.jarvis_core.audio_system
                print("🎤 Using direct NEXUS AI core audio system")
            elif hasattr(jarvis_bridge.jarvis_instance, 'audio_system'):
                audio_system = jarvis_bridge.jarvis_instance.audio_system
                print("🎤 Using bridge audio system fallback")
            else:
                self.root.after(0, lambda: self.on_voice_error("No audio system available"))
                return
                
            # Check microphone availability
            try:
                import speech_recognition as sr
                # Test microphone access
                with sr.Microphone() as source:
                    pass  # Just test if we can access microphone
            except Exception as mic_error:
                self.root.after(0, lambda: self.on_voice_error(f"Microphone access failed: {mic_error}"))
                return
            
            # Enhanced voice recognition with same settings as terminal
            try:
                with sr.Microphone() as source:
                    # Show listening status
                    self.root.after(0, lambda: self.update_status("● 🎤 Listening... Speak now!"))
                    
                    # Use the exact same recognition logic as terminal
                    recognizer = audio_system.recognizer
                    print("🎤 Listening...")
                    
                    # Quick ambient noise adjustment (same as terminal)
                    recognizer.adjust_for_ambient_noise(source, duration=0.3)
                    
                    # Listen with same settings as terminal version  
                    audio = recognizer.listen(
                        source, 
                        timeout=10,  # Same as terminal DEFAULT_TIMEOUT
                        phrase_time_limit=4.0  # Same as terminal config
                    )
                
                # Show processing status
                self.root.after(0, lambda: self.update_status("● 🔄 Processing speech..."))
                
                # Recognize speech (same as terminal)
                text = recognizer.recognize_google(audio)
                print(f"👤 You said: {text}")
                
                if text:
                    # Update GUI on main thread
                    self.root.after(0, lambda: self.on_voice_recognized(text))
                else:
                    self.root.after(0, lambda: self.on_voice_timeout())
                    
            except sr.WaitTimeoutError:
                print("⏰ Listening timeout")
                self.root.after(0, lambda: self.on_voice_timeout())
            except sr.UnknownValueError:
                print("❓ Could not understand audio")
                self.root.after(0, lambda: self.on_voice_error("Could not understand audio - try speaking more clearly"))
            except sr.RequestError as e:
                print(f"🚫 Recognition service error: {e}")
                self.root.after(0, lambda: self.on_voice_error(f"Recognition service error: {e}"))
            except Exception as e:
                print(f"🎤 Microphone error: {e}")
                self.root.after(0, lambda: self.on_voice_error(f"Recognition error: {e}"))
                
        except ImportError:
            self.root.after(0, lambda: self.on_voice_error("Speech recognition library not installed"))
        except Exception as e:
            print(f"❌ Voice processing error: {e}")
            self.root.after(0, lambda: self.on_voice_error(str(e)))
    
    def on_voice_recognized(self, text):
        """Handle successful voice recognition"""
        self.voice_button.config(text="🎤 Click to Speak", bg='#0078d4')
        self.update_status(f"● ✅ Heard: {text}")
        
        # Set the recognized text in the input field
        self.text_entry.delete(0, tk.END)
        self.text_entry.insert(0, text)
        
        # Process the command
        self.on_text_submit()
        
        self.show_notification("Voice Recognized", f"Heard: {text}")
    
    def on_voice_timeout(self):
        """Handle voice recognition timeout"""
        self.voice_button.config(text="🎤 Click to Speak", bg='#0078d4')
        self.update_status("● ⏰ Listening timeout - No speech detected")
        self.show_notification("Voice Timeout", "No speech detected within 10 seconds - try again")
    
    def on_voice_error(self, error):
        """Handle voice recognition error"""
        self.voice_button.config(text="🎤 Click to Speak", bg='#0078d4')
        self.update_status(f"● ❌ Voice error: {error}")
        self.show_notification("Voice Error", f"Voice recognition error: {error}")
        
    def simulate_voice_input(self):
        """Simulate voice input (replace with actual voice recognition)"""
        # Temporary simulation - in real implementation, this would be voice recognition
        self.voice_button.config(text="🎤 Click to Speak", bg='#0078d4')
        self.update_status("● Ready")
        
        # For now, focus on text input
        self.text_entry.focus_set()
        messagebox.showinfo("Voice Input", "Voice recognition will be implemented in next update.\nPlease use text input for now.")
        
    def on_text_submit(self, event=None):
        """Handle text command submission"""
        command = self.text_entry.get().strip()
        if not command:
            return
            
        self.text_entry.delete(0, tk.END)
        self.add_to_history(command)
        
        # Add to processing queue
        self.command_queue.put(command)
        self.update_status("● Processing...")

    def on_confirm_click(self):
        """Send a confirm command for pending plan execution."""
        self.add_to_history("confirm")
        self.command_queue.put("confirm")
        self.update_status("● Confirming pending action...")

    def on_cancel_click(self):
        """Send a cancel command for pending plan execution."""
        self.add_to_history("cancel")
        self.command_queue.put("cancel")
        self.update_status("● Cancelling pending action...")
        
    def display_response(self, response, command):
        """Display NEXUS AI response"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        self.response_text.insert(tk.END, f"[{timestamp}] You: {command}\n")
        self.response_text.insert(tk.END, f"[{timestamp}] NEXUS AI: {response}\n\n")
        self.response_text.see(tk.END)
        
        self.update_status("● Ready")
        
    def display_error(self, error):
        """Display error message"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.response_text.insert(tk.END, f"[{timestamp}] Error: {error}\n\n")
        self.response_text.see(tk.END)
        self.update_status("● Error")
        
    def add_to_history(self, command):
        """Add command to history"""
        self.history_listbox.insert(0, f"{datetime.now().strftime('%H:%M')} - {command}")
        
        # Keep only last 10 commands
        if self.history_listbox.size() > 10:
            self.history_listbox.delete(tk.END)
            
    def on_personality_change(self, event):
        """Handle personality mode change using direct core"""
        personality = self.personality_var.get()
        
        # Set personality in direct core if available
        if self.jarvis_core:
            self.jarvis_core.personality = personality
            self.current_personality = personality
            print(f"✅ Direct core personality changed to: {personality}")
            response = f"Personality changed to {personality}"
        else:
            # Fallback to bridge
            response = jarvis_bridge.set_personality(personality)
            print(f"✅ Bridge personality changed: {response}")
            
        self.update_status(f"● {response}")

    def show_command_palette(self):
        """Open a searchable command palette with quick-run actions."""
        palette = tk.Toplevel(self.root)
        palette.title("Command Palette")
        palette.geometry("560x420")
        palette.configure(bg='#1e1e1e')
        palette.transient(self.root)
        palette.grab_set()

        frame = ttk.Frame(palette, style='Dark.TFrame')
        frame.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

        ttk.Label(frame, text="Command Palette", font=('Arial', 14, 'bold'), style='Dark.TLabel').pack(anchor=tk.W)
        ttk.Label(frame, text="Double-click a command to send it.", style='Dark.TLabel').pack(anchor=tk.W, pady=(0, 10))

        command_list = tk.Listbox(frame, bg='#2d2d2d', fg='white', selectbackground='#0078d4')
        command_list.pack(fill=tk.BOTH, expand=True)

        samples = []
        if self.jarvis_core:
            info = self.jarvis_core.command_processor.get_available_commands()
            samples.extend(info.get('command_examples', []))

        if not samples:
            samples = [
                'help',
                'install vscode',
                'option 1',
                'confirm',
                'save macro morning as open chrome, open vscode',
                'run macro morning',
            ]

        for item in samples:
            command_list.insert(tk.END, item)

        def _run_selected(_event=None):
            if not command_list.curselection():
                return
            command = command_list.get(command_list.curselection()[0])
            self.text_entry.delete(0, tk.END)
            self.text_entry.insert(0, command)
            self.on_text_submit()
            palette.destroy()

        command_list.bind('<Double-Button-1>', _run_selected)
        ttk.Button(frame, text='Run Selected', style='Dark.TButton', command=_run_selected).pack(side=tk.LEFT, pady=(10, 0))
        ttk.Button(frame, text='Close', style='Dark.TButton', command=palette.destroy).pack(side=tk.RIGHT, pady=(10, 0))
            
    def show_help(self):
        """Show help dialog with available commands"""
        help_window = tk.Toplevel(self.root)
        help_window.title("NEXUS AI Commands Help")
        help_window.geometry("500x400")
        help_window.configure(bg='#1e1e1e')
        help_window.transient(self.root)
        help_window.grab_set()
        
        # Center the help window
        help_window.geometry("+%d+%d" % (self.root.winfo_rootx() + 150, 
                                       self.root.winfo_rooty() + 50))
        
        # Help content
        help_frame = ttk.Frame(help_window, style='Dark.TFrame')
        help_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        ttk.Label(help_frame, text="Available Commands", 
                 font=('Arial', 16, 'bold'), style='Dark.TLabel').pack(pady=(0, 20))
        
        # Commands list
        commands_text = scrolledtext.ScrolledText(help_frame,
                                                 font=('Courier', 10),
                                                 bg='#2d2d2d',
                                                 fg='white',
                                                 wrap=tk.WORD,
                                                 height=15)
        commands_text.pack(fill=tk.BOTH, expand=True, pady=(0, 20))
        
        # Get and display available commands
        commands = jarvis_bridge.get_available_commands()
        status = jarvis_bridge.get_status()
        
        help_text = f"Status: {'✅ Full Core Available' if status['core_available'] else '⚠️ Fallback Mode'}\n"
        help_text += f"Commands Processed: {status['commands_processed']}\n"
        help_text += f"Current Personality: {status['current_personality']}\n\n"
        help_text += "Available Commands:\n" + "="*50 + "\n\n"
        
        for cmd in commands:
            help_text += f"• {cmd}\n"
        
        if not status['core_available']:
            help_text += "\n" + "="*50 + "\n"
            help_text += "Note: Currently running in fallback mode.\n"
            help_text += "Full functionality will be available once core integration is complete.\n"
            help_text += "Try basic commands like 'hello', 'time', 'help', or 'test'."
        
        commands_text.insert(tk.END, help_text)
        commands_text.config(state=tk.DISABLED)
        
        ttk.Button(help_frame, text="Close", style='Dark.TButton',
                  command=help_window.destroy).pack(pady=(0, 0))
        
    def show_settings(self):
        """Show comprehensive settings dialog"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("NEXUS AI Settings")
        settings_window.geometry("600x500")
        settings_window.configure(bg='#1e1e1e')
        settings_window.transient(self.root)
        settings_window.grab_set()
        
        # Center the settings window
        settings_window.geometry("+%d+%d" % (self.root.winfo_rootx() + 100, 
                                           self.root.winfo_rooty() + 50))
        
        # Main frame with tabs
        main_frame = ttk.Frame(settings_window, style='Dark.TFrame')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Title
        ttk.Label(main_frame, text="NEXUS AI Settings", 
                 font=('Arial', 16, 'bold'), style='Dark.TLabel').pack(pady=(0, 20))
        
        # Create notebook for tabs
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True, pady=(0, 20))
        
        # General Settings Tab
        general_frame = ttk.Frame(notebook, style='Dark.TFrame')
        notebook.add(general_frame, text='General')
        
        self.create_general_settings(general_frame)
        
        # Audio Settings Tab  
        audio_frame = ttk.Frame(notebook, style='Dark.TFrame')
        notebook.add(audio_frame, text='Audio')
        
        self.create_audio_settings(audio_frame)
        
        # Advanced Settings Tab
        advanced_frame = ttk.Frame(notebook, style='Dark.TFrame')
        notebook.add(advanced_frame, text='Advanced')
        
        self.create_advanced_settings(advanced_frame)
        
        # Button frame
        button_frame = ttk.Frame(main_frame, style='Dark.TFrame')
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Save Settings", style='Dark.TButton',
                  command=lambda: self.save_all_settings(settings_window)).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Cancel", style='Dark.TButton',
                  command=settings_window.destroy).pack(side=tk.LEFT)
        
        # Show current status
        status = jarvis_bridge.get_status()
        status_text = f"Status: {'✅ Full Core' if status['core_available'] else '⚠️ Fallback Mode'}"
        ttk.Label(button_frame, text=status_text, style='Dark.TLabel').pack(side=tk.RIGHT)
    
    def create_general_settings(self, parent):
        """Create general settings tab"""
        # Startup settings
        startup_frame = ttk.LabelFrame(parent, text="Startup Options", style='Dark.TFrame')
        startup_frame.pack(fill=tk.X, pady=10, padx=10)
        
        self.start_minimized_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(startup_frame, text="Start minimized to tray", 
                       variable=self.start_minimized_var, style='Dark.TCheckbutton').pack(anchor=tk.W, padx=10, pady=5)
        
        self.auto_start_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(startup_frame, text="Start with Windows", 
                       variable=self.auto_start_var, style='Dark.TCheckbutton').pack(anchor=tk.W, padx=10, pady=5)
        
        # UI Settings
        ui_frame = ttk.LabelFrame(parent, text="User Interface", style='Dark.TFrame')
        ui_frame.pack(fill=tk.X, pady=10, padx=10)
        
        ttk.Label(ui_frame, text="Theme:", style='Dark.TLabel').pack(anchor=tk.W, padx=10, pady=5)
        self.theme_var = tk.StringVar(value="Dark")
        theme_combo = ttk.Combobox(ui_frame, textvariable=self.theme_var,
                                  values=["Dark", "Light", "Auto"], state="readonly")
        theme_combo.pack(anchor=tk.W, padx=10, pady=5)
    
    def create_audio_settings(self, parent):
        """Create audio settings tab"""
        # Voice settings
        voice_frame = ttk.LabelFrame(parent, text="Voice Recognition", style='Dark.TFrame')
        voice_frame.pack(fill=tk.X, pady=10, padx=10)
        
        self.voice_enabled_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(voice_frame, text="Enable voice recognition", 
                       variable=self.voice_enabled_var, style='Dark.TCheckbutton').pack(anchor=tk.W, padx=10, pady=5)
        
        ttk.Label(voice_frame, text="Voice timeout (seconds):", style='Dark.TLabel').pack(anchor=tk.W, padx=10, pady=5)
        self.voice_timeout_var = tk.IntVar(value=10)
        timeout_spin = tk.Spinbox(voice_frame, from_=5, to=30, textvariable=self.voice_timeout_var,
                                 bg='#333333', fg='white')
        timeout_spin.pack(anchor=tk.W, padx=10, pady=5)
        
        # TTS settings
        tts_frame = ttk.LabelFrame(parent, text="Text-to-Speech", style='Dark.TFrame')
        tts_frame.pack(fill=tk.X, pady=10, padx=10)
        
        self.tts_enabled_var = tk.BooleanVar(value=False)  # Disabled by default as per your setup
        ttk.Checkbutton(tts_frame, text="Enable text-to-speech responses", 
                       variable=self.tts_enabled_var, style='Dark.TCheckbutton').pack(anchor=tk.W, padx=10, pady=5)
    
    def create_advanced_settings(self, parent):
        """Create advanced settings tab"""
        # AI Settings
        ai_frame = ttk.LabelFrame(parent, text="AI Configuration", style='Dark.TFrame')
        ai_frame.pack(fill=tk.X, pady=10, padx=10)
        
        status = jarvis_bridge.get_status()
        
        ttk.Label(ai_frame, text=f"Current AI: {'Ollama Local' if status['core_available'] else 'Fallback'}", 
                 style='Dark.TLabel').pack(anchor=tk.W, padx=10, pady=5)
        
        ttk.Label(ai_frame, text="Response timeout (seconds):", style='Dark.TLabel').pack(anchor=tk.W, padx=10, pady=5)
        self.ai_timeout_var = tk.IntVar(value=15)
        ai_timeout_spin = tk.Spinbox(ai_frame, from_=5, to=60, textvariable=self.ai_timeout_var,
                                    bg='#333333', fg='white')
        ai_timeout_spin.pack(anchor=tk.W, padx=10, pady=5)
        
        # Security settings
        security_frame = ttk.LabelFrame(parent, text="Security", style='Dark.TFrame')
        security_frame.pack(fill=tk.X, pady=10, padx=10)
        
        ttk.Label(security_frame, text="Rate limit (commands per minute):", style='Dark.TLabel').pack(anchor=tk.W, padx=10, pady=5)
        self.rate_limit_var = tk.IntVar(value=60)
        rate_spin = tk.Spinbox(security_frame, from_=10, to=120, textvariable=self.rate_limit_var,
                              bg='#333333', fg='white')
        rate_spin.pack(anchor=tk.W, padx=10, pady=5)

        self.safe_mode_var = tk.BooleanVar(value=self.settings.get('safe_mode', True))
        ttk.Checkbutton(
            security_frame,
            text="Safe mode (confirm risky actions)",
            variable=self.safe_mode_var,
            style='Dark.TCheckbutton'
        ).pack(anchor=tk.W, padx=10, pady=5)

        tools_frame = ttk.LabelFrame(parent, text="Tools", style='Dark.TFrame')
        tools_frame.pack(fill=tk.X, pady=10, padx=10)
        ttk.Button(
            tools_frame,
            text="Run Onboarding Again",
            style='Dark.TButton',
            command=self.show_onboarding_wizard
        ).pack(anchor=tk.W, padx=10, pady=8)
    
    def save_all_settings(self, window):
        """Save all settings and close dialog"""
        settings = self._collect_current_settings()
        
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)

            # Apply critical settings immediately
            self.min_command_interval = max(0.2, 60.0 / max(settings.get('rate_limit', 60), 1))
            if hasattr(self, 'jarvis_core') and self.jarvis_core:
                self.jarvis_core.command_processor.tts_enabled = settings.get('tts_enabled', False)
                self.jarvis_core.command_processor.set_safe_mode(settings.get('safe_mode', True))

            self.settings.update(settings)
            
            self.show_notification("Settings Saved", "Settings have been saved successfully")
            window.destroy()
            
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save settings: {str(e)}")
        
    def load_settings(self):
        """Load settings from file"""
        try:
            with open(self.settings_file, 'r', encoding='utf-8') as f:
                settings = json.load(f)
            
            # Apply loaded settings
            if 'personality' in settings:
                self.personality_var.set(settings['personality'])
            
            if 'window_geometry' in settings:
                self.root.geometry(settings['window_geometry'])
                
            return settings
            
        except FileNotFoundError:
            # Return default settings
            return {
                'start_minimized': False,
                'auto_start': False,
                'theme': 'Dark',
                'voice_enabled': True,
                'voice_timeout': 10,
                'tts_enabled': False,
                'ai_timeout': 15,
                'rate_limit': 60,
                'personality': 'friendly',
                'safe_mode': True,
                'onboarding_completed': False,
            }
        except Exception as e:
            print(f"Error loading settings: {e}")
            return {}
        
    def update_status(self, status):
        """Update status display"""
        self.status_label.config(text=status)
        
    def center_window(self):
        """Center the window on screen"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        
    def create_app_icon(self):
        """Create application icon (placeholder)"""
        # This would create or load an actual icon file
        # For now, return None to use default
        return None
        
    def on_window_close(self):
        """Handle window close button - minimize to tray instead of closing"""
        self.save_settings()
        self.minimize_to_tray()
    
    def on_window_minimize(self, event):
        """Handle window minimize event"""
        if event.widget == self.root and self.root.state() == 'iconic':
            # Optional: minimize to tray when minimized
            # self.minimize_to_tray()
            pass
    
    def minimize_to_tray(self):
        """Minimize application to system tray"""
        self.tray_manager.minimize_to_tray()
        self.show_notification("NEXUS AI Minimized", "NEXUS AI is now running in the system tray")
    
    def show_notification(self, title, message):
        """Show a brief notification (can be enhanced with toast notifications)"""
        # For now, just update the response area briefly
        if hasattr(self, 'response_text'):
            timestamp = datetime.now().strftime("%H:%M:%S")
            self.response_text.insert(tk.END, f"[{timestamp}] {title}: {message}\n")
            self.response_text.see(tk.END)
            
            # Clear after 3 seconds
            def clear_notification():
                try:
                    lines = self.response_text.get("1.0", tk.END).split('\n')
                    if len(lines) > 10:  # Keep only recent messages
                        self.response_text.delete("1.0", "3.0")
                except:
                    pass
            
            self.root.after(3000, clear_notification)
        
    def on_closing(self):
        """Handle application closing"""
        # Stop command processing thread
        self.command_queue.put(None)
        
        # Save any settings
        self.save_settings()
        
        self.root.destroy()
        
    def save_settings(self):
        """Save application settings"""
        settings = self._collect_current_settings()
        
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=2)
        except:
            pass  # Ignore save errors for now

    def show_onboarding_wizard(self):
        """Show first-run onboarding and health checks."""
        wizard = tk.Toplevel(self.root)
        wizard.title("NEXUS AI - First Run Setup")
        wizard.geometry("640x520")
        wizard.configure(bg='#1e1e1e')
        wizard.transient(self.root)
        wizard.grab_set()

        frame = ttk.Frame(wizard, style='Dark.TFrame')
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        ttk.Label(
            frame,
            text="Welcome to NEXUS AI",
            font=('Arial', 18, 'bold'),
            style='Dark.TLabel'
        ).pack(anchor=tk.W)

        ttk.Label(
            frame,
            text="Let's configure voice, AI, personality, and safety defaults.",
            style='Dark.TLabel'
        ).pack(anchor=tk.W, pady=(4, 14))

        checks = self._run_onboarding_checks()
        checks_box = tk.Text(
            frame,
            height=8,
            bg='#2d2d2d',
            fg='white',
            relief='flat',
            wrap=tk.WORD,
        )
        checks_box.pack(fill=tk.X)
        checks_box.insert(tk.END, "Startup checks:\n")
        checks_box.insert(tk.END, f"• Microphone access: {checks['microphone']}\n")
        checks_box.insert(tk.END, f"• GROQ_API_KEY: {checks['api_key']}\n")
        checks_box.insert(tk.END, f"• TTS engine (Windows SAPI): {checks['tts']}\n")
        checks_box.insert(tk.END, f"• AI core availability: {checks['core']}\n")
        checks_box.config(state=tk.DISABLED)

        prefs_frame = ttk.Frame(frame, style='Dark.TFrame')
        prefs_frame.pack(fill=tk.X, pady=(16, 0))

        ttk.Label(prefs_frame, text="Default personality", style='Dark.TLabel').grid(row=0, column=0, sticky='w')
        onboarding_personality = tk.StringVar(value=self.settings.get('personality', 'friendly'))
        personality_combo = ttk.Combobox(
            prefs_frame,
            textvariable=onboarding_personality,
            values=list(PERSONALITIES.keys()),
            state='readonly'
        )
        personality_combo.grid(row=0, column=1, sticky='we', padx=(12, 0), pady=(0, 10))

        onboarding_voice = tk.BooleanVar(value=self.settings.get('voice_enabled', True))
        ttk.Checkbutton(
            prefs_frame,
            text="Enable voice recognition",
            variable=onboarding_voice,
            style='Dark.TCheckbutton'
        ).grid(row=1, column=0, columnspan=2, sticky='w', pady=(0, 8))

        onboarding_tts = tk.BooleanVar(value=self.settings.get('tts_enabled', False))
        ttk.Checkbutton(
            prefs_frame,
            text="Enable spoken responses (TTS)",
            variable=onboarding_tts,
            style='Dark.TCheckbutton'
        ).grid(row=2, column=0, columnspan=2, sticky='w', pady=(0, 8))

        onboarding_safe_mode = tk.BooleanVar(value=self.settings.get('safe_mode', True))
        ttk.Checkbutton(
            prefs_frame,
            text="Safe mode (ask confirmation for risky actions)",
            variable=onboarding_safe_mode,
            style='Dark.TCheckbutton'
        ).grid(row=3, column=0, columnspan=2, sticky='w', pady=(0, 8))

        prefs_frame.grid_columnconfigure(1, weight=1)

        action_frame = ttk.Frame(frame, style='Dark.TFrame')
        action_frame.pack(fill=tk.X, pady=(20, 0))

        def _finish_onboarding():
            self.personality_var.set(onboarding_personality.get())
            self.settings['personality'] = onboarding_personality.get()
            self.settings['voice_enabled'] = onboarding_voice.get()
            self.settings['tts_enabled'] = onboarding_tts.get()
            self.settings['safe_mode'] = onboarding_safe_mode.get()
            self.settings['onboarding_completed'] = True

            if self.jarvis_core:
                self.jarvis_core.personality = onboarding_personality.get()
                self.jarvis_core.command_processor.tts_enabled = onboarding_tts.get()
                self.jarvis_core.command_processor.set_safe_mode(onboarding_safe_mode.get())

            self.save_settings()
            wizard.destroy()
            self.show_notification("Onboarding Complete", "NEXUS AI is configured and ready.")

        def _skip_onboarding():
            self.settings['onboarding_completed'] = True
            self.save_settings()
            wizard.destroy()
            self.show_notification("Onboarding Skipped", "You can configure everything in Settings anytime.")

        ttk.Button(action_frame, text="Skip", style='Dark.TButton', command=_skip_onboarding).pack(side=tk.LEFT)
        ttk.Button(action_frame, text="Finish Setup", style='Dark.TButton', command=_finish_onboarding).pack(side=tk.RIGHT)

    def _run_onboarding_checks(self):
        """Run lightweight runtime checks to guide first-time setup."""
        checks = {
            'microphone': 'unknown',
            'api_key': 'missing',
            'tts': 'ready',
            'core': 'unavailable',
        }

        checks['api_key'] = 'present' if os.environ.get('GROQ_API_KEY') else 'missing'
        checks['core'] = 'available' if self.jarvis_core else 'unavailable'

        try:
            import speech_recognition as sr
            with sr.Microphone() as source:
                _ = source
            checks['microphone'] = 'ready'
        except Exception:
            checks['microphone'] = 'not available'

        return checks

    def _collect_current_settings(self):
        """Collect current settings with safe defaults for persistence."""
        return {
            'start_minimized': bool(getattr(self, 'start_minimized_var', tk.BooleanVar(value=self.settings.get('start_minimized', False))).get()),
            'auto_start': bool(getattr(self, 'auto_start_var', tk.BooleanVar(value=self.settings.get('auto_start', False))).get()),
            'theme': str(getattr(self, 'theme_var', tk.StringVar(value=self.settings.get('theme', 'Dark'))).get()),
            'voice_enabled': bool(getattr(self, 'voice_enabled_var', tk.BooleanVar(value=self.settings.get('voice_enabled', True))).get()),
            'voice_timeout': int(getattr(self, 'voice_timeout_var', tk.IntVar(value=self.settings.get('voice_timeout', 10))).get()),
            'tts_enabled': bool(getattr(self, 'tts_enabled_var', tk.BooleanVar(value=self.settings.get('tts_enabled', False))).get()),
            'ai_timeout': int(getattr(self, 'ai_timeout_var', tk.IntVar(value=self.settings.get('ai_timeout', 15))).get()),
            'rate_limit': int(getattr(self, 'rate_limit_var', tk.IntVar(value=self.settings.get('rate_limit', 60))).get()),
            'personality': self.personality_var.get(),
            'window_geometry': self.root.geometry(),
            'safe_mode': bool(getattr(self, 'safe_mode_var', tk.BooleanVar(value=self.settings.get('safe_mode', True))).get()),
            'onboarding_completed': bool(self.settings.get('onboarding_completed', False)),
        }

def main():
    """Main application entry point"""
    root = tk.Tk()
    app = JarvisGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
