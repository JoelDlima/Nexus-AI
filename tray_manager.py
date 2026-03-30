"""
NEXUS AI System Tray Integration
================================

Professional system tray functionality with minimize-to-tray,
quick actions, and status monitoring.
"""

import tkinter as tk
from PIL import Image, ImageDraw
import pystray
import threading
from pystray import MenuItem as item
import sys
import os

class JarvisTrayManager:
    """Manages system tray integration for NEXUS AI GUI"""
    
    def __init__(self, gui_instance):
        self.gui = gui_instance
        self.tray_icon = None
        self.tray_thread = None
        self.is_running = False
        
    def create_tray_icon(self):
        """Create the system tray icon"""
        # Create a simple icon (you can replace with a proper icon file later)
        image = Image.new('RGB', (64, 64), color='#0078d4')
        draw = ImageDraw.Draw(image)
        
        # Draw a simple "N" for NEXUS AI
        draw.text((20, 15), "N", fill='white', font=None)
        
        return image
    
    def create_tray_menu(self):
        """Create the context menu for system tray"""
        from jarvis_bridge import jarvis_bridge
        status = jarvis_bridge.get_status()
        
        # Status indicator
        status_text = f"✅ Ready ({status['current_personality']})" if status['core_available'] else "⚠️ Fallback Mode"
        
        menu = pystray.Menu(
            item(status_text, None, enabled=False),
            pystray.Menu.SEPARATOR,
            item('Show NEXUS AI', self.show_gui, default=True),
            item('Quick Commands', pystray.Menu(
                item('Time', lambda: self.quick_command('time')),
                item('Date', lambda: self.quick_command('date')),
                item('Help', lambda: self.quick_command('help'))
            )),
            item('Personality', pystray.Menu(
                *[item(p.title(), lambda _, p=p: self.change_personality(p), 
                      radio=True, checked=lambda p=p: status['current_personality']==p) 
                  for p in status['personalities']]
            )),
            pystray.Menu.SEPARATOR,
            item('Settings', self.show_settings),
            item('Exit', self.quit_app)
        )
        
        return menu
    
    def show_gui(self, icon=None, item=None):
        """Show the main GUI window"""
        if self.gui.root.state() == 'withdrawn':
            self.gui.root.deiconify()
        
        self.gui.root.lift()
        self.gui.root.focus_force()
        
    def quick_command(self, command):
        """Execute a quick command from tray"""
        from jarvis_bridge import jarvis_bridge
        response = jarvis_bridge.process_command(command)
        
        # Show a brief notification (you can enhance this)
        self.gui.show_notification(f"Command: {command}", response[:100])
        
    def change_personality(self, personality):
        """Change personality from tray menu"""
        from jarvis_bridge import jarvis_bridge
        jarvis_bridge.set_personality(personality)
        
        # Update GUI if visible
        if self.gui.root.state() != 'withdrawn':
            self.gui.personality_var.set(personality)
            self.gui.update_status(f"● Personality changed to {personality}")
    
    def show_settings(self, icon=None, item=None):
        """Show settings from tray"""
        self.show_gui()
        self.gui.show_settings()
    
    def minimize_to_tray(self):
        """Minimize the application to system tray"""
        self.gui.root.withdraw()
        
        if not self.is_running:
            self.start_tray()
    
    def start_tray(self):
        """Start the system tray icon"""
        if self.is_running:
            return
            
        self.is_running = True
        icon_image = self.create_tray_icon()
        menu = self.create_tray_menu()
        
        self.tray_icon = pystray.Icon(
            "NEXUS AI",
            icon_image,
            "NEXUS AI Assistant",
            menu
        )
        
        # Start tray in separate thread
        self.tray_thread = threading.Thread(target=self.tray_icon.run, daemon=True)
        self.tray_thread.start()
    
    def quit_app(self, icon=None, item=None):
        """Quit the entire application"""
        self.is_running = False
        
        if self.tray_icon:
            self.tray_icon.stop()
        
        # Close the main GUI
        self.gui.root.quit()
        self.gui.root.destroy()
        
        # Force exit if needed
        sys.exit(0)
    
    def update_tray_status(self, status_text):
        """Update the tray icon tooltip"""
        if self.tray_icon:
            self.tray_icon.title = f"NEXUS AI - {status_text}"
