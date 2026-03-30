"""
NEXUS AI Configuration Module
=============================

This module contains all configuration constants and settings for the NEXUS AI assistant.
"""

# Personality configurations
PERSONALITIES = {
    "friendly": {
        "prefix": "",
        "suffix": "",
        "tone": "warm and helpful",
        "description": "Warm and helpful personality"
    },
    "sarcastic": {
        "prefix": "",
        "suffix": "",
        "tone": "witty and playful",
        "description": "Sarcastic and witty personality"
    },
    "robotic": {
        "prefix": "",
        "suffix": "",
        "tone": "precise and formal",
        "description": "Mechanical and formal personality"
    },
}

# System applications that can be opened
ALLOWED_SYSTEM_ACTIONS = {
    # System Utilities
    "control panel": ["control"],
    "task manager": ["taskmgr"],
    "registry editor": ["regedit"],
    "device manager": ["devmgmt.msc"],
    "system information": ["msinfo32"],
    "system configuration": ["msconfig"],
    "services": ["services.msc"],
    "group policy": ["gpedit.msc"],
    "computer management": ["compmgmt.msc"],
    "disk management": ["diskmgmt.msc"],
    "event viewer": ["eventvwr"],
    
    # Windows Settings
    "settings": ["ms-settings:"],
    "windows settings": ["ms-settings:"],
    "system settings": ["ms-settings:"],
    "pc settings": ["ms-settings:"],
    "windows update": ["ms-settings:windowsupdate"],
    "display settings": ["ms-settings:display"],
    "sound settings": ["ms-settings:sound"],
    "network settings": ["ms-settings:network"],
    "bluetooth settings": ["ms-settings:bluetooth"],
    "privacy settings": ["ms-settings:privacy"],
    "accounts settings": ["ms-settings:accounts"],
    "apps settings": ["ms-settings:appsfeatures"],
    "storage settings": ["ms-settings:storagesense"],
    
    # Performance Tools
    "performance monitor": ["perfmon"],
    "resource monitor": ["resmon"],
    
    # Applications
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "paint": ["mspaint"],
    "character map": ["charmap"],
    "windows media player": ["wmplayer"],
    
    # Microsoft Office Suite (using full paths)
    "excel": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE"],
    "word": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE"],
    "powerpoint": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE"],
    "outlook": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\OUTLOOK.EXE"],
    "onenote": ["onenote"],
    "teams": ["ms-teams:"],
    "onedrive": ["onedrive"],
    "skype": ["skype:"],
    "access": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\MSACCESS.EXE"],
    "publisher": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\MSPUB.EXE"],
    "visio": ["visio"],
    "project": ["winproj"],
    
    # Microsoft Office Alternatives (if available)
    "microsoft word": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE"],
    "microsoft excel": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE"],
    "microsoft powerpoint": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE"],
    "microsoft outlook": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\OUTLOOK.EXE"],
    "microsoft teams": ["ms-teams:"],
    "microsoft onenote": ["onenote"],
    "microsoft access": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\MSACCESS.EXE"],
    "microsoft publisher": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\MSPUB.EXE"],
    "microsoft visio": ["visio"],
    "microsoft project": ["winproj"],
    
    # Office Shortcuts
    "sheets": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE"],  # Common nickname for Excel
    "slides": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE"],  # Common nickname for PowerPoint
    "docs": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE"],  # Common nickname for Word
    "presentation": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\POWERPNT.EXE"],
    "spreadsheet": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\EXCEL.EXE"],
    "document": ["C:\\Program Files\\Microsoft Office\\root\\Office16\\WINWORD.EXE"],
    
    # Microsoft Edge and Internet
    "edge": ["msedge"],
    "microsoft edge": ["msedge"],
    "internet explorer": ["iexplore"],
    
    # Browsers (use 'start' to let Windows find the registered app)
    "chrome": ["cmd", "/c", "start", "chrome"],
    "google chrome": ["cmd", "/c", "start", "chrome"],
    "firefox": ["cmd", "/c", "start", "firefox"],
    "mozilla firefox": ["cmd", "/c", "start", "firefox"],
    "brave": ["cmd", "/c", "start", "brave"],
    "opera": ["cmd", "/c", "start", "opera"],
    
    # Visual Studio Family
    "visual studio": ["cmd", "/c", "start", "devenv"],
    "visual studio code": ["cmd", "/c", "start", "", "code"],
    "vs code": ["cmd", "/c", "start", "", "code"],
    "vscode": ["cmd", "/c", "start", "", "code"],
    "code": ["cmd", "/c", "start", "", "code"],
    
    # Microsoft Store Apps
    "store": ["ms-windows-store:"],
    "microsoft store": ["ms-windows-store:"],
    "mail": ["ms-outlook:"],
    "calendar": ["outlookcal:"],
    "photos": ["ms-photos:"],
    "movies": ["ms-xboxvideo:"],
    "groove music": ["mswindowsmusic:"],
    "weather": ["bingweather:"],
    "news": ["bingnews:"],
    "maps": ["bingmaps:"],
    
    # Xbox and Gaming
    "xbox": ["ms-gamingoverlay:"],
    "xbox app": ["ms-gamingoverlay:"],
    "game bar": ["ms-gamebar:"],
    
    # Accessibility
    "magnifier": ["magnify"],
    "on screen keyboard": ["osk"],
    
    # System Tools
    "file explorer": ["explorer"],
    "command prompt": ["cmd"],
    "powershell": ["powershell"],
    "snipping tool": ["snippingtool"],
    "sound recorder": ["soundrecorder"],
    "disk cleanup": ["cleanmgr"],
    
    # Modern Apps
    "windows defender": ["windowsdefender:"],
    "settings": ["ms-settings:"],
}

# Applications that can be closed (process name mapping)
APP_PROCESS_NAMES = {
    "notepad": "notepad.exe",
    "calculator": "CalculatorApp.exe",  # Windows 10/11 UWP Calculator 
    "paint": "mspaint.exe",
    "command prompt": "cmd.exe",
    "powershell": "powershell.exe",
    "registry editor": "regedit.exe",
    "task manager": "taskmgr.exe",
    "character map": "charmap.exe",
    "magnifier": "magnify.exe",
    "on screen keyboard": "osk.exe",
    "sound recorder": "soundrecorder.exe",
    "windows media player": "wmplayer.exe",
    "performance monitor": "perfmon.exe",
    "resource monitor": "resmon.exe",
    
    # Microsoft Office Suite
    "excel": "excel.exe",
    "word": "winword.exe",
    "powerpoint": "powerpnt.exe",
    "outlook": "outlook.exe",
    "onenote": "onenote.exe",
    "teams": "ms-teams.exe",
    "onedrive": "onedrive.exe",
    "skype": "skype.exe",
    "access": "msaccess.exe",
    "publisher": "mspub.exe",
    "visio": "visio.exe",
    "project": "winproj.exe",
    
    # Office Aliases
    "microsoft word": "winword.exe",
    "microsoft excel": "excel.exe",
    "microsoft powerpoint": "powerpnt.exe",
    "microsoft outlook": "outlook.exe",
    "microsoft teams": "ms-teams.exe",
    "microsoft onenote": "onenote.exe",
    "microsoft access": "msaccess.exe",
    "microsoft publisher": "mspub.exe",
    "microsoft visio": "visio.exe",
    "microsoft project": "winproj.exe",
    "sheets": "excel.exe",
    "slides": "powerpnt.exe",
    "docs": "winword.exe",
    "presentation": "powerpnt.exe",
    "spreadsheet": "excel.exe",
    "document": "winword.exe",
    
    # Browsers
    "edge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "internet explorer": "iexplore.exe",
    "chrome": "chrome.exe",
    "google chrome": "chrome.exe",
    "firefox": "firefox.exe",
    "mozilla firefox": "firefox.exe",
    
    # Windows Settings and System Apps
    "settings": "SystemSettings.exe",
    "windows settings": "SystemSettings.exe",
    "system settings": "SystemSettings.exe",
    "pc settings": "SystemSettings.exe",
    "control panel": "control.exe",
    "device manager": "DeviceMgr.exe",
    "system information": "msinfo32.exe",
    "disk management": "diskmgmt.msc",
    "services": "services.msc",
    "event viewer": "eventvwr.exe",
    "computer management": "compmgmt.msc",
    "system configuration": "msconfig.exe",
    "group policy": "gpedit.msc",
    "disk cleanup": "cleanmgr.exe",
    "windows defender": "MsMpEng.exe",
    
    # File Explorer
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "this pc": "explorer.exe",
    "my computer": "explorer.exe",
    
    # Media and Graphics
    "windows media player": "wmplayer.exe",
    "photos": "Microsoft.Photos.exe",
    "movies tv": "Video.UI.exe",
    "groove music": "Music.UI.exe",
    
    # Development Tools
    "visual studio": "devenv.exe",
    "visual studio code": "Code.exe",
    "vs code": "Code.exe",
    "vscode": "Code.exe",
    "code": "Code.exe",
    
    # Text Editors
    "wordpad": "wordpad.exe",
    
    # Visual Studio
    "visual studio": "devenv.exe",
    "visual studio code": "code.exe",
    "vs code": "code.exe",
    "code": "code.exe",
}

# Audio settings
AUDIO_CONFIG = {
    "temp_file_suffix": ".mp3",
    "cleanup_delay": 0.2,
    "language": "en"
}

# Recognition settings - Optimized for responsiveness
RECOGNITION_CONFIG = {
    "timeout": 10,  # 2 seconds longer timeout for user to start speaking
    "ambient_noise_duration": 0.3,  # Faster ambient noise adjustment
    "phrase_timeout": 4.0  # More time between words - prevents cutting off sentences
}

# Default settings
DEFAULT_PERSONALITY = "friendly"
DEFAULT_TIMEOUT = 5

# System control commands for volume, brightness, etc.
SYSTEM_CONTROLS = {
    "volume": {
        "set": "nircmd.exe setsysvolume",  # Fallback to Windows built-in if nircmd not available
        "mute": "nircmd.exe mutesysvolume 1",
        "unmute": "nircmd.exe mutesysvolume 0",
        "up": "nircmd.exe changesysvolume 6553",  # Increase by 10%
        "down": "nircmd.exe changesysvolume -6553"  # Decrease by 10%
    },
    "brightness": {
        "set": "powershell (Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{})",
        "up": "powershell $brightness = (Get-WmiObject -Namespace root\\wmi -Class WmiMonitorBrightness).CurrentBrightness; if($brightness -lt 95) { (Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, $brightness + 10) }",
        "down": "powershell $brightness = (Get-WmiObject -Namespace root\\wmi -Class WmiMonitorBrightness).CurrentBrightness; if($brightness -gt 5) { (Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, $brightness - 10) }"
    }
}

# Window management commands
WINDOW_CONTROLS = {
    "minimize_all": "powershell (New-Object -ComObject Shell.Application).MinimizeAll()",
    "show_desktop": "powershell (New-Object -ComObject Shell.Application).ToggleDesktop()",
    "tile_windows": "powershell Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Win32 { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); } '; [Win32]::ShowWindow([Win32]::GetForegroundWindow(), 3)",
    "maximize_window": "powershell Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Win32 { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); } '; [Win32]::ShowWindow([Win32]::GetForegroundWindow(), 3)",
    "minimize_window": "powershell Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Win32 { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); } '; [Win32]::ShowWindow([Win32]::GetForegroundWindow(), 2)"
}
