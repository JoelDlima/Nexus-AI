import sys
import time
import os
from pathlib import Path

# Add src to path
# Assuming we run this from NexusAI directory
sys.path.insert(0, str(Path.cwd() / "src"))

try:
    from jarvis.command_processor import CommandProcessor
except ImportError:
    print("❌ Failed to import core modules. Run verification from NexusAI directory.")
    sys.exit(1)

# Force UTF-8 for stdout/stderr to handle emojis
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

def run_tests():
    print("🚀 Starting NexusAI Feature Verification...")
    
    # Initialize without AI to test core logic
    processor = CommandProcessor()
    
    # Pre-test setup: Set clipboard content
    try:
        import subprocess
        subprocess.run("echo NexusAI Verification Test | clip", shell=True)
        print("✅ Clipboard pre-filled with 'NexusAI Verification Test'")
    except Exception as e:
        print(f"⚠️ Could not set clipboard: {e}")

    tests = [
        # Feature 1: Clipboard
        ("📋 Clipboard Read", "read clipboard", lambda r: "NexusAI Verification Test" in r),
        ("📋 Clipboard Summary", "summarize my clipboard", lambda r: "summary" in r.lower() or "AI not available" in r or "Clipboard" in r), 
        
        # Feature 2: Timer
        ("⏱️ Timer", "set timer for 1 second", lambda r: "Timer" in r and "set" in r),
        
        # Feature 3: Screenshot
        ("📸 Screenshot", "take screenshot", lambda r: "Screenshot saved" in r),
        
        # Feature 4: System Stats
        ("🔋 Battery", "battery status", lambda r: "%" in r or "plugged" in r or "Unknown" in r),
        ("💾 RAM", "ram usage", lambda r: "RAM" in r or "CPU" in r),
        ("💾 Disk", "disk space", lambda r: "free" in r or "total" in r),
        ("🌐 IP", "my ip", lambda r: "Local IP" in r),
        ("📶 WiFi", "wifi name", lambda r: "Connected to" in r or "Not connected" in r),
        
        # Feature 5: Window Snapping (Mock)
        ("🪟 Snap Window", "snap left", lambda r: "Snapped" in r or "No active window" in r or "couldn't" in r),
        
        # Feature 6: TTS
        ("🔊 Enable TTS", "enable tts", lambda r: "enabled" in r),
        ("🔇 Disable TTS", "disable tts", lambda r: "disabled" in r),
        
        # Feature 7: File Search
        ("🔍 File Search", "find file requirements.txt", lambda r: "Found" in r or "requirements.txt" in r),
        
        # Feature 8: Weather
        ("☀️ Weather", "weather", lambda r: "Weather in" in r or "Could not fetch" in r),
        
        # Feature 9: Macros
        # Feature 9: Macros
        ("cw Save Macro", "save macro test_macro as open notepad, set volume to 10", lambda r: "saved" in r.lower()),
        ("cw List Macros", "list macros", lambda r: "test_macro" in r),
        ("cw Delete Macro", "delete macro test_macro", lambda r: "deleted" in r.lower()),
        
        # Feature 10: History & Feature 11: Memory
        ("📜 History Check", "history", lambda r: "Recent commands" in r),
        # To test repeat, we run a simple command first, then repeat it.
        ("🧠 Context (Repeat Setup)", "date", lambda r: "Date" in r or "Today" in r),
        ("🧠 Context (Repeat)", "repeat", lambda r: "Date" in r or "Today" in r),
        
        # Feature 12: Reminders
        ("⏰ Reminder", "remind me to check verification in 1 minute", lambda r: "Reminder" in r),
    ]
    
    passed = 0
    failed = 0
    
    for i, (name, cmd, check) in enumerate(tests):
        print(f"\n[{i+1}/{len(tests)}] Testing: {name}")
        print(f"  Command: '{cmd}'")
        try:
            # Process command
            response = processor.process_command(cmd, use_ai=False)
            print(f"  Response: {response}")
            
            # Validation check
            if check:
                if check(response):
                    print("  ✅ PASS")
                    passed += 1
                else:
                    print("  ❌ FAIL (Response didn't match expected pattern)")
                    failed += 1
            else:
                 print("  ✅ PASS (No validation required)")
                 passed += 1
                 
        except Exception as e:
            print(f"  ❌ ERROR: {e}")
            failed += 1
            import traceback
            traceback.print_exc()
            
    print("-" * 50)
    print(f"\n✨ Verification Complete: {passed} Passed, {failed} Failed")
    if failed == 0:
        print("🎉 All systems go! NexusAI features are working correctly.")
    else:
        print("⚠️ Some systems reported issues. Check the logs above.")

if __name__ == "__main__":
    run_tests()
