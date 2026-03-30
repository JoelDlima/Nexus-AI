"""
NexusAI System Actions Module
==============================

Handles system application launching and management with security controls.
"""

import subprocess
import webbrowser
import re
import os
import time
import shutil
import ctypes
import html
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from .config import ALLOWED_SYSTEM_ACTIONS, APP_PROCESS_NAMES, SYSTEM_CONTROLS, WINDOW_CONTROLS


class SystemActions:
    """Manages system application launching and closing."""
    
    def __init__(self):
        self.allowed_actions = ALLOWED_SYSTEM_ACTIONS.copy()
        self.closeable_apps = APP_PROCESS_NAMES.copy()
        self._start_menu_cache = None
    
    # ── Universal App Discovery ─────────────────────────────────
    
    def _get_start_menu_apps(self) -> Dict[str, str]:
        """Build a cache of all Start Menu shortcuts (.lnk files)."""
        if self._start_menu_cache is not None:
            return self._start_menu_cache
        
        apps = {}
        search_dirs = [
            os.path.join(os.environ.get('APPDATA', ''), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
            os.path.join(os.environ.get('PROGRAMDATA', 'C:\\ProgramData'), 'Microsoft', 'Windows', 'Start Menu', 'Programs'),
        ]
        
        for search_dir in search_dirs:
            if not os.path.exists(search_dir):
                continue
            for root, dirs, files in os.walk(search_dir):
                for f in files:
                    if f.lower().endswith('.lnk'):
                        name = f[:-4].lower()  # Remove .lnk
                        apps[name] = os.path.join(root, f)
        
        self._start_menu_cache = apps
        print(f"\U0001f4f1 Discovered {len(apps)} installed apps from Start Menu")
        return apps
    
    def find_and_open_app(self, app_name: str) -> Tuple[bool, str]:
        """
        Universal app finder — searches whitelist, Start Menu, PATH, and Windows registry.
        Returns (success, message).
        """
        app_lower = app_name.lower().strip()
        
        # 1. Check whitelist first (fast path for known apps)
        if app_lower in self.allowed_actions:
            if self.open_application(app_lower):
                return True, f"Opening {app_name}."
        
        # 2. Search Start Menu shortcuts
        start_apps = self._get_start_menu_apps()
        
        # Exact match
        if app_lower in start_apps:
            try:
                os.startfile(start_apps[app_lower])
                print(f"\u2705 Found in Start Menu: {app_lower}")
                return True, f"Opening {app_name}."
            except Exception:
                pass
        
        # Partial match (pick shortest matching name)
        matches = [(n, p) for n, p in start_apps.items() if app_lower in n or n in app_lower]
        if matches:
            best = min(matches, key=lambda x: len(x[0]))
            try:
                os.startfile(best[1])
                print(f"\u2705 Found in Start Menu: {best[0]}")
                return True, f"Opening {best[0].title()}."
            except Exception:
                pass
        
        # 3. Try shutil.which (on PATH)
        exe = shutil.which(app_lower) or shutil.which(app_lower + '.exe')
        if exe:
            try:
                subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print(f"\u2705 Found on PATH: {exe}")
                return True, f"Opening {app_name}."
            except Exception:
                pass
        
        # 4. Try cmd /c start (searches Windows App Paths registry)
        try:
            result = subprocess.run(
                ["cmd", "/c", "start", "", app_lower],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                print(f"\u2705 Opened via start: {app_lower}")
                return True, f"Opening {app_name}."
        except Exception:
            pass
        
        return False, f"Sorry, I couldn't find '{app_name}' on your PC. Make sure it's installed."
    
    # ── Typing / Keyboard Simulation ────────────────────────────
    
    def type_text(self, text: str, delay: float = 2.0) -> bool:
        """Type text into the currently active window using clipboard + Ctrl+V."""
        try:
            time.sleep(delay)  # Wait for the target app to be ready
            
            # Copy text to clipboard via PowerShell
            escaped = text.replace("'", "''")
            subprocess.run(
                ["powershell", "-Command", f"Set-Clipboard -Value '{escaped}'"],
                capture_output=True, timeout=5
            )
            
            # Simulate Ctrl+V using Windows keybd_event
            user32 = ctypes.windll.user32
            VK_CONTROL = 0x11
            VK_V = 0x56
            
            time.sleep(0.1)
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_V, 0, 0, 0)
            time.sleep(0.05)
            user32.keybd_event(VK_V, 0, 2, 0)   # key up
            user32.keybd_event(VK_CONTROL, 0, 2, 0)  # key up
            
            print(f"\u2328\ufe0f Typed: {text[:50]}{'...' if len(text) > 50 else ''}")
            return True
        except Exception as e:
            print(f"\u274c Failed to type: {e}")
            return False
    
    def open_application(self, app_name: str) -> bool:
        """
        Open a whitelisted system application.
        
        Args:
            app_name: Name of the application to open
            
        Returns:
            True if successfully launched, False otherwise
        """
        if app_name not in self.allowed_actions:
            print(f"❌ Application '{app_name}' not in whitelist")
            return False

        command = self.allowed_actions[app_name]
        
        try:
            # Handle URI schemes differently (like ms-settings:, ms-teams:)
            if isinstance(command, list) and len(command) == 1 and command[0].endswith(':'):
                os.startfile(command[0])
                print(f"✅ Launched: {app_name}")
                return True
            
            # Try subprocess.Popen first
            process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            print(f"✅ Launched: {app_name} (PID: {process.pid})")
            return True
            
        except FileNotFoundError:
            # Fallback 1: try os.startfile (works for registered apps)
            try:
                target = command[0] if isinstance(command, list) and len(command) == 1 else None
                if target:
                    os.startfile(target)
                    print(f"✅ Launched via startfile: {app_name}")
                    return True
            except Exception:
                pass
            
            # Fallback 2: try cmd /c start (searches Windows App Paths registry)
            try:
                target = command[0] if isinstance(command, list) and len(command) == 1 else app_name
                subprocess.Popen(
                    ["cmd", "/c", "start", "", target],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                print(f"✅ Launched via start: {app_name}")
                return True
            except Exception as e2:
                print(f"❌ All launch methods failed for {app_name}: {e2}")
                return False
            
        except Exception as e:
            print(f"❌ Failed to launch {app_name}: {e}")
            return False
    
    def close_application(self, app_name: str) -> bool:
        """
        Close ANY running application by intelligent process detection.
        
        Args:
            app_name: Name of the application to close
            
        Returns:
            True if successfully closed, False otherwise
        """
        try:
            # Step 1: Check if it's in our predefined list (for exact matches)
            if app_name in self.closeable_apps:
                process_name = self.closeable_apps[app_name]
                result = subprocess.run([
                    "taskkill", "/f", "/im", process_name
                ], capture_output=True, text=True, check=False)
                
                if result.returncode == 0:
                    print(f"✅ Closed: {app_name}")
                    return True
                elif "not found" in result.stderr.lower():
                    print(f"ℹ️ {app_name} was not running")
                    return True
            
            # Step 2: Universal process detection - find running processes
            print(f"🔍 Searching for running processes matching '{app_name}'...")
            
            # Get all running processes
            result = subprocess.run([
                "powershell", "-Command", 
                "Get-Process | Select-Object ProcessName, Id, MainWindowTitle | ConvertTo-Json"
            ], capture_output=True, text=True, check=False)
            
            if result.returncode == 0:
                import json
                try:
                    processes = json.loads(result.stdout)
                    if not isinstance(processes, list):
                        processes = [processes] if processes else []
                    
                    # Find matching processes
                    matching_processes = []
                    app_name_lower = app_name.lower()
                    
                    for proc in processes:
                        if not isinstance(proc, dict):
                            continue
                            
                        proc_name = str(proc.get('ProcessName', '')).lower()
                        window_title = str(proc.get('MainWindowTitle', '')).lower()
                        
                        # Match by process name or window title
                        if (app_name_lower in proc_name or 
                            proc_name in app_name_lower or
                            (window_title and app_name_lower in window_title) or
                            (window_title and any(word in window_title for word in app_name_lower.split()))):
                            
                            matching_processes.append(proc)
                    
                    if matching_processes:
                        print(f"🎯 Found {len(matching_processes)} matching process(es)")
                        
                        # Try to close each matching process
                        closed_count = 0
                        for proc in matching_processes:
                            proc_name = proc.get('ProcessName', '')
                            proc_id = proc.get('Id', '')
                            
                            # Skip critical system processes
                            if proc_name.lower() in ['explorer', 'winlogon', 'csrss', 'lsass', 'services', 'smss']:
                                print(f"⚠️ Skipping system process: {proc_name}")
                                continue
                            
                            # Try to kill by process ID (more reliable)
                            kill_result = subprocess.run([
                                "taskkill", "/f", "/pid", str(proc_id)
                            ], capture_output=True, text=True, check=False)
                            
                            if kill_result.returncode == 0:
                                print(f"✅ Closed process: {proc_name} (PID: {proc_id})")
                                closed_count += 1
                            else:
                                print(f"⚠️ Could not close: {proc_name} (PID: {proc_id})")
                        
                        if closed_count > 0:
                            print(f"✅ Successfully closed {closed_count} process(es) for '{app_name}'")
                            return True
                        else:
                            print(f"❌ Could not close any processes for '{app_name}'")
                            return False
                    
                    else:
                        print(f"❌ No running processes found matching '{app_name}'")
                        return False
                        
                except json.JSONDecodeError:
                    print(f"❌ Error parsing process list")
                    return False
            
            # Step 3: Fallback - try common process name variations
            print(f"🔄 Trying common variations for '{app_name}'...")
            common_variations = [
                f"{app_name}.exe",
                f"{app_name}App.exe", 
                app_name.replace(" ", ""),
                app_name.replace(" ", "").lower(),
                app_name.split()[0] if " " in app_name else app_name
            ]
            
            for variation in common_variations:
                result = subprocess.run([
                    "taskkill", "/f", "/im", variation
                ], capture_output=True, text=True, check=False)
                
                if result.returncode == 0:
                    print(f"✅ Closed: {app_name} (via {variation})")
                    return True
            
            print(f"❌ Could not find or close '{app_name}'")
            return False
                
        except Exception as e:
            print(f"❌ Error closing {app_name}: {e}")
            return False
    
    def open_website(self, url: str) -> bool:
        """
        Open a website in the default browser.
        
        Args:
            url: URL to open
            
        Returns:
            True if successfully opened, False otherwise
        """
        try:
            # Add protocol if missing
            if not url.startswith(('http://', 'https://')):
                url = f'https://{url}'
            
            webbrowser.open(url)
            print(f"🌐 Opened website: {url}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to open website {url}: {e}")
            return False
    
    def search_web(self, query: str) -> bool:
        """
        Perform a web search using the default browser.
        
        Args:
            query: Search query
            
        Returns:
            True if successfully opened search, False otherwise
        """
        try:
            search_url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
            webbrowser.open(search_url)
            print(f"🔍 Searching for: {query}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to search for {query}: {e}")
            return False

    def _find_brave_executable(self) -> Optional[str]:
        """Find the Brave executable path on Windows."""
        candidates = [
            shutil.which("brave"),
            shutil.which("brave.exe"),
            os.path.join(os.environ.get("ProgramFiles", ""), "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "BraveSoftware", "Brave-Browser", "Application", "brave.exe"),
        ]

        for candidate in candidates:
            if candidate and os.path.exists(candidate):
                return candidate
        return None

    def open_url_in_brave(self, url: str) -> bool:
        """Open a URL explicitly in Brave, without relying on default browser settings."""
        try:
            if not url.startswith(("http://", "https://")):
                url = f"https://{url}"

            brave_path = self._find_brave_executable()
            if brave_path:
                subprocess.Popen([brave_path, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                print(f"🌐 Opened URL in Brave: {url}")
                return True

            fallback = subprocess.run(
                ["cmd", "/c", "start", "", "brave", url],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            if fallback.returncode == 0:
                print(f"🌐 Opened URL in Brave via shell fallback: {url}")
                return True

            print(f"❌ Brave launch fallback failed: {fallback.stderr.strip()}")
            return False
        except Exception as e:
            print(f"❌ Failed to open URL in Brave: {e}")
            return False

    def search_youtube_videos(self, query: str, limit: int = 3, prefer_music: bool = False) -> List[Dict[str, str]]:
        """Fetch top YouTube search results and optionally rerank for music playback."""
        sanitized = query.strip()
        if not sanitized:
            return []

        search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(sanitized)
        request = urllib.request.Request(
            search_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
                )
            },
        )

        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                html_body = response.read().decode("utf-8", errors="ignore")
        except Exception as e:
            print(f"❌ Failed to fetch YouTube results: {e}")
            return []

        pattern = re.compile(
            r'"videoRenderer":\{"videoId":"(?P<video_id>[^"]+)".*?'
            r'"title":\{"runs":\[\{"text":"(?P<title>[^"]+)"\}\].*?'
            r'"ownerText":\{"runs":\[\{"text":"(?P<channel>[^"]+)".*?'
            r'(?:"lengthText":\{"simpleText":"(?P<duration>[^"]+)"\})?',
            re.DOTALL,
        )

        seen_ids = set()
        scored_results: List[Dict[str, Any]] = []
        result_index = 0
        for match in pattern.finditer(html_body):
            video_id = match.group("video_id")
            if not video_id or video_id in seen_ids:
                continue

            seen_ids.add(video_id)
            title = html.unescape(match.group("title") or "Untitled")
            channel = html.unescape(match.group("channel") or "Unknown channel")
            duration = html.unescape(match.group("duration") or "")
            score = self._score_youtube_result(query, title, channel, duration) if prefer_music else 0.0

            scored_results.append(
                {
                    "index": result_index,
                    "score": score,
                    "video_id": video_id,
                    "title": title,
                    "channel": channel,
                    "duration": duration,
                }
            )
            result_index += 1
            if len(scored_results) >= 25:
                break

        if prefer_music:
            scored_results.sort(key=lambda item: (-float(item.get("score", 0.0)), int(item.get("index", 0))))

        trimmed = scored_results[: max(1, limit)]
        return [
            {
                "video_id": str(item.get("video_id", "")),
                "title": str(item.get("title", "Untitled")),
                "channel": str(item.get("channel", "Unknown channel")),
                "duration": str(item.get("duration", "")),
            }
            for item in trimmed
        ]

    def _parse_duration_seconds(self, duration_text: str) -> int:
        """Parse duration text like 3:45 or 1:02:11 into total seconds."""
        cleaned = duration_text.strip()
        if not cleaned:
            return 0
        if not re.fullmatch(r'\d{1,2}(?::\d{2}){1,2}', cleaned):
            return 0

        parts = [int(p) for p in cleaned.split(":")]
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        return 0

    def _score_youtube_result(self, query: str, title: str, channel: str, duration: str) -> float:
        """Score YouTube results so likely official song videos rank above playlists and loops."""
        score = 0.0
        query_lower = query.lower()
        title_lower = title.lower()
        channel_lower = channel.lower()

        artist_part = ""
        song_part = ""
        by_match = re.search(r'(.+?)\s+by\s+(.+)', query_lower)
        if by_match:
            song_part = by_match.group(1).strip()
            artist_part = by_match.group(2).strip()

        query_tokens = [token for token in re.findall(r'[a-z0-9]+', query_lower) if len(token) > 1]
        for token in query_tokens:
            if token in title_lower:
                score += 1.4
            if token in channel_lower:
                score += 0.8

        if artist_part and song_part:
            if artist_part in title_lower and song_part in title_lower:
                score += 6.0
            if artist_part in channel_lower:
                score += 2.5

        title_token_hits = sum(1 for token in query_tokens if token in title_lower)
        if query_tokens and title_token_hits >= max(2, len(query_tokens) - 1):
            score += 3.0

        if query_lower in title_lower:
            score += 3.0

        positive_markers = [
            "official", "official video", "music video", "vevo", "topic", "records", "ncs", "release",
        ]
        for marker in positive_markers:
            if marker in title_lower or marker in channel_lower:
                score += 2.2

        negative_markers = [
            "1 hour", "2 hour", "10 hours", "hour loop", "loop", "playlist", "mix", "compilation",
            "best of", "greatest hits", "live stream", "livestream", "slowed", "reverb", "bass boosted",
            "nightcore", "8d", "fanmade", "pov", "meme", "visualizer", "status", "amv", "edit",
            "shorts", "reaction", "deleted", "privated", "private video",
        ]
        for marker in negative_markers:
            if marker in title_lower or marker in channel_lower:
                score -= 3.6

        if "#" in title:
            score -= 1.0

        if "lyrics" in title_lower and "lyrics" not in query_lower:
            score -= 1.5

        seconds = self._parse_duration_seconds(duration)
        if 120 <= seconds <= 420:
            score += 2.0
        elif seconds > 1800:
            score -= 3.0
        elif seconds > 3600:
            score -= 5.0

        return score

    def play_youtube_video_in_brave(self, video_id: str) -> bool:
        """Open a specific YouTube video in Brave with autoplay enabled."""
        cleaned_video_id = video_id.strip()
        if not cleaned_video_id:
            return False

        watch_url = (
            f"https://www.youtube.com/watch?v={urllib.parse.quote_plus(cleaned_video_id)}"
            "&autoplay=1&playnext=1"
        )
        return self.open_url_in_brave(watch_url)

    def find_install_options(self, package_name: str) -> List[Dict[str, Any]]:
        """Return ranked install options for a package request."""
        options: List[Dict[str, Any]] = []
        normalized = self._normalize_install_query(package_name)
        if not normalized:
            return options

        if shutil.which("winget"):
            candidates = self._search_winget_candidates(normalized)
            if candidates:
                for candidate in candidates[:4]:
                    name = candidate.get("name", normalized)
                    pkg_id = candidate.get("id")
                    preview = f"winget install --id '{pkg_id}' --accept-source-agreements --accept-package-agreements"
                    options.append({
                        "source": "winget",
                        "trust": "high",
                        "preview": preview,
                        "command_args": [
                            "winget",
                            "install",
                            "--id",
                            pkg_id,
                            "--accept-source-agreements",
                            "--accept-package-agreements",
                        ],
                        "type": "terminal",
                        "note": f"Matched package: {name}",
                    })
            else:
                options.append({
                    "source": "winget",
                    "trust": "high",
                    "preview": f"winget install --name '{normalized}' --accept-source-agreements --accept-package-agreements",
                    "command_args": [
                        "winget",
                        "install",
                        "--name",
                        normalized,
                        "--accept-source-agreements",
                        "--accept-package-agreements",
                    ],
                    "type": "terminal",
                    "note": "No exact ID match found; using name-based install.",
                })

        if shutil.which("choco"):
            options.append({
                "source": "chocolatey",
                "trust": "medium",
                "preview": f"choco install {normalized} -y",
                "command_args": ["choco", "install", normalized, "-y"],
                "type": "terminal",
                "note": "Fallback package manager option.",
            })

        options.append({
            "source": "website",
            "trust": "medium",
            "preview": f"Open official download search page for '{normalized}'",
            "url": f"https://www.google.com/search?q={normalized.replace(' ', '+')}+official+download",
            "type": "website",
            "note": "Use when package manager install is unavailable or fails.",
        })

        return options

    def execute_install_option(self, option: Dict[str, Any], run_as_admin: bool = False) -> Tuple[bool, str]:
        """Execute a selected install option produced by find_install_options."""
        option_type = option.get("type")
        if option_type == "website":
            url = option.get("url")
            if not url:
                return False, "Missing website URL for selected install option."
            if self.open_website(str(url)):
                return True, "Opened install page in browser."
            return False, "Could not open browser for website install option."

        command_args = option.get("command_args")
        if option_type != "terminal" or not isinstance(command_args, list) or not command_args:
            return False, "Invalid install option payload."

        try:
            if run_as_admin:
                return self._execute_install_as_admin(command_args, str(option.get("source", "unknown source")))

            result = subprocess.run(
                command_args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=900,
                check=False,
            )
            terminal_report = self._format_terminal_report(command_args, result.returncode, result.stdout, result.stderr)
            if result.returncode == 0:
                return True, (
                    f"Installer command completed successfully via {option.get('source', 'unknown source')}.\n\n"
                    f"{terminal_report}"
                )

            return False, f"Installer command failed.\n\n{terminal_report}"
        except FileNotFoundError:
            return False, "Installer tool is not available on this system."
        except subprocess.TimeoutExpired:
            return False, "Installer command timed out before completion."
        except Exception as e:
            return False, f"Install execution error: {e}"

    def _execute_install_as_admin(self, command_args: List[str], source: str) -> Tuple[bool, str]:
        """Launch installer through elevated PowerShell. User confirms via UAC prompt."""
        escaped_args = [arg.replace("'", "''") for arg in command_args]
        command_literal = "@(" + ",".join([f"'{arg}'" for arg in escaped_args]) + ")"

        ps_script = (
            "$cmd=" + command_literal + "; "
            "$exe=$cmd[0]; "
            "$argList=($cmd[1..($cmd.Length-1)] -join ' '); "
            "$p=Start-Process -FilePath $exe -ArgumentList $argList -Verb RunAs -Wait -PassThru; "
            "if($null -eq $p){ exit 1 }; "
            "exit $p.ExitCode"
        )

        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="ignore",
            timeout=900,
            check=False,
        )

        terminal_report = self._format_terminal_report(
            ["powershell", "-Command", "Start-Process -Verb RunAs ..."],
            result.returncode,
            result.stdout,
            result.stderr,
        )

        if result.returncode == 0:
            return True, (
                f"Installer command completed successfully via {source} with elevation.\n\n"
                f"{terminal_report}"
            )

        if "operation was canceled by the user" in (result.stderr or "").lower():
            return False, "UAC prompt was canceled by user."

        return False, f"Installer command failed in admin mode.\n\n{terminal_report}"

    def verify_install(self, package_name: str) -> str:
        """Best-effort post-install verification for user feedback."""
        normalized = package_name.strip()
        if not normalized:
            return "Verification skipped: package name missing."

        exe_name = normalized.split()[0].lower()
        found = shutil.which(exe_name) or shutil.which(f"{exe_name}.exe")
        if found:
            return f"Verification: executable detected at {found}."

        # Winget can still show installed package even when executable name differs.
        if shutil.which("winget"):
            try:
                result = subprocess.run(
                    ["winget", "list", "--name", normalized],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=20,
                    check=False,
                )
                if result.returncode == 0 and normalized.lower() in (result.stdout or "").lower():
                    return "Verification: package appears in winget list. You may need to restart your terminal for PATH updates."
            except Exception:
                pass

        return "Verification warning: package not detected yet. If installation just completed, restart terminal/session and try again."

    def _normalize_install_query(self, package_name: str) -> str:
        """Normalize install query phrases to package search terms."""
        normalized = package_name.strip().lower()
        normalized = re.sub(r'\s+', ' ', normalized)

        filler_patterns = [
            r'\s+for\s+me.*$',
            r'\s+using\s+(?:powershell|cmd|command\s*prompt|terminal).*$' ,
            r'\s+via\s+(?:powershell|cmd|terminal).*$' ,
            r'\s+in\s+(?:powershell|cmd|terminal).*$' ,
            r'\s+please$',
            r'\s+now$',
        ]
        for pattern in filler_patterns:
            normalized = re.sub(pattern, '', normalized, flags=re.IGNORECASE).strip()

        alias_map = {
            "ms powerpoint": "powerpoint",
            "microsoft powerpoint": "powerpoint",
            "ms word": "word",
            "microsoft word": "word",
            "ms excel": "excel",
            "microsoft excel": "excel",
        }
        return alias_map.get(normalized, normalized)

    def _search_winget_candidates(self, query: str) -> List[Dict[str, str]]:
        """Search winget and parse the best candidate rows."""
        try:
            result = subprocess.run(
                ["winget", "search", query],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=20,
                check=False,
            )
            if result.returncode != 0:
                return []

            rows: List[Dict[str, str]] = []
            tokens = [token for token in query.lower().split() if token]

            for raw_line in (result.stdout or "").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("Name") or line.startswith("-"):
                    continue
                if line.lower().startswith("the source"):
                    continue
                if re.match(r'^\d+[\w.\-]*\s+tag:', line, flags=re.IGNORECASE):
                    continue

                name = ""
                pkg_id = ""

                # Normal table rows typically separate Name and Id by 2+ spaces.
                columns = re.split(r'\s{2,}', line)
                if len(columns) >= 2:
                    name = columns[0].strip()
                    pkg_id = columns[1].strip()
                else:
                    # Some rows can collapse to single-spacing. Use package-id pattern fallback.
                    fallback_match = re.match(
                        r'^(?P<name>.+?)\s+(?P<id>[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)+)\s*$',
                        line,
                    )
                    if fallback_match:
                        name = fallback_match.group("name").strip()
                        pkg_id = fallback_match.group("id").strip()

                valid_id = re.fullmatch(r'[A-Za-z][A-Za-z0-9]*(?:[._-][A-Za-z0-9]+)+', pkg_id or "") is not None
                if not valid_id:
                    id_candidates = [
                        item for item in re.findall(r'[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)+', line)
                        if item and item[0].isalpha()
                    ]
                    if id_candidates:
                        pkg_id = id_candidates[-1]
                        name = line.replace(pkg_id, '').strip()

                if not name or not pkg_id:
                    continue

                score = 0
                text_for_match = f"{name} {pkg_id}".lower()
                for token in tokens:
                    if token in text_for_match:
                        score += 1
                if query.lower() in text_for_match:
                    score += 2
                if "microsoft.office" in pkg_id.lower():
                    score += 3
                if any(noise in text_for_match for noise in ["converter", "viewer", "component"]):
                    score -= 1

                rows.append({"name": name, "id": pkg_id, "score": str(score)})

            rows.sort(key=lambda row: int(row.get("score", "0")), reverse=True)
            deduped: List[Dict[str, str]] = []
            seen_ids = set()
            for row in rows:
                pkg_id = row["id"].lower()
                if pkg_id in seen_ids:
                    continue
                seen_ids.add(pkg_id)
                deduped.append({"name": row["name"], "id": row["id"]})
            return deduped
        except Exception:
            return []

    def _format_terminal_report(self, command_args: List[str], code: int, stdout: str, stderr: str) -> str:
        """Create compact terminal-style output for UI display."""
        command_preview = " ".join(command_args)
        clean_stdout = self._compact_terminal_text(stdout)
        clean_stderr = self._compact_terminal_text(stderr)

        lines = [
            "Terminal execution:",
            f"$ {command_preview}",
            f"exit_code: {code}",
        ]
        if clean_stdout:
            lines.append("stdout:")
            lines.append(clean_stdout)
        if clean_stderr:
            lines.append("stderr:")
            lines.append(clean_stderr)
        return "\n".join(lines)

    def _compact_terminal_text(self, text: str) -> str:
        """Reduce noisy installer output while preserving useful diagnostics."""
        if not text:
            return ""

        lines = []
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            if re.fullmatch(r'[-\\|/ ]+', line):
                continue
            if line.lower().startswith("downloading ") and len(line) > 120:
                line = line[:117] + "..."
            lines.append(line)

        if len(lines) > 14:
            lines = lines[:14] + ["... (output truncated)"]
        return "\n".join(lines)
    
    def control_volume(self, action: str, value: Optional[int] = None) -> bool:
        """
        Control system volume using reliable Windows methods.
        
        Args:
            action: Volume action (set, mute, unmute, up, down)
            value: Volume level (0-100) for 'set' action
            
        Returns:
            True if successful, False otherwise
        """
        try:
            import ctypes
            from ctypes import wintypes
            
            # Use Windows API for reliable volume control
            user32 = ctypes.windll.user32
            
            if action == "up":
                # Send VK_VOLUME_UP (0xAF)
                user32.keybd_event(0xAF, 0, 0, 0)
                user32.keybd_event(0xAF, 0, 2, 0)
                print("🔊 Volume up")
                return True
                
            elif action == "down":
                # Send VK_VOLUME_DOWN (0xAE)
                user32.keybd_event(0xAE, 0, 0, 0)
                user32.keybd_event(0xAE, 0, 2, 0)
                print("🔊 Volume down")
                return True
                
            elif action in ["mute", "unmute"]:
                # Send VK_VOLUME_MUTE (0xAD)
                user32.keybd_event(0xAD, 0, 0, 0)
                user32.keybd_event(0xAD, 0, 2, 0)
                print("🔊 Volume mute toggled")
                return True
                
            elif action == "set" and value is not None:
                # Use keyboard events: volume down 50x (→ 0%), then up value/2x
                VK_VOLUME_DOWN = 0xAE
                VK_VOLUME_UP = 0xAF
                
                for _ in range(50):
                    user32.keybd_event(VK_VOLUME_DOWN, 0, 0, 0)
                    user32.keybd_event(VK_VOLUME_DOWN, 0, 2, 0)
                
                steps = value // 2
                for _ in range(steps):
                    user32.keybd_event(VK_VOLUME_UP, 0, 0, 0)
                    user32.keybd_event(VK_VOLUME_UP, 0, 2, 0)
                
                print(f"🔊 Volume set to {value}%")
                return True
                
            return False
                
        except Exception as e:
            print(f"❌ Volume control error: {e}")
            return False
    
    def control_brightness(self, action: str, value: Optional[int] = None) -> bool:
        """
        Control screen brightness.
        
        Args:
            action: Brightness action (set, up, down)
            value: Brightness level (0-100) for 'set' action
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Try Get-WmiObject first (works on most laptops including Dell)
            if action == "set" and value is not None:
                cmd = f'powershell -Command "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{value})"'
            elif action == "up":
                cmd = 'powershell -Command "$b=(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness; if($b -lt 95){(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,$b+10)}"'
            elif action == "down":
                cmd = 'powershell -Command "$b=(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness; if($b -gt 5){(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,$b-10)}"'
            else:
                return False
            
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and not result.stderr.strip():
                print(f"🌞 Brightness {action}" + (f" to {value}%" if value else ""))
                return True
            
            # Fallback: try Get-CimInstance
            cmd_fallback = cmd.replace('Get-WmiObject', 'Get-CimInstance').replace('-Class ', '-ClassName ')
            result2 = subprocess.run(cmd_fallback, shell=True, capture_output=True, text=True, timeout=5)
            if result2.returncode == 0 and not result2.stderr.strip():
                print(f"🌞 Brightness {action}" + (f" to {value}%" if value else ""))
                return True
            
            print(f"⚠️ Brightness control failed. Error: {result.stderr.strip() or result2.stderr.strip()}")
            return False
            
        except Exception as e:
            print(f"❌ Failed to control brightness: {e}")
            return False
    
    def manage_windows(self, action: str) -> bool:
        """
        Manage windows and desktop.
        
        Args:
            action: Window action (minimize_all, show_desktop, maximize_window, minimize_window)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if action == "minimize_all":
                cmd = "powershell (New-Object -ComObject Shell.Application).MinimizeAll()"
            elif action == "show_desktop":
                cmd = "powershell (New-Object -ComObject Shell.Application).ToggleDesktop()"
            elif action == "maximize_window":
                cmd = "powershell Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Win32 { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); }'; [Win32]::ShowWindow([Win32]::GetForegroundWindow(), 3)"
            elif action == "minimize_window":
                cmd = "powershell Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class Win32 { [DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); [DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow(); }'; [Win32]::ShowWindow([Win32]::GetForegroundWindow(), 2)"
            else:
                return False
                
            subprocess.run(cmd, shell=True, check=True, capture_output=True, timeout=3)
            action_names = {
                "minimize_all": "Minimized all windows",
                "show_desktop": "Showing desktop", 
                "maximize_window": "Maximized current window",
                "minimize_window": "Minimized current window"
            }
            print(f"🪟 {action_names.get(action, f'Window action: {action}')}")
            return True
            
        except Exception as e:
            print(f"❌ Failed window management: {e}")
            return False
    
    def lock_screen(self) -> bool:
        """Lock the Windows screen."""
        try:
            subprocess.run("rundll32.exe user32.dll,LockWorkStation", shell=True, check=True)
            print("🔒 Screen locked")
            return True
        except Exception as e:
            print(f"❌ Failed to lock screen: {e}")
            return False
    
    def open_command_prompt(self, admin: bool = False) -> bool:
        """
        Open Command Prompt or PowerShell.
        
        Args:
            admin: Whether to open as administrator
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if admin:
                # Open as administrator
                subprocess.run([
                    "powershell", "Start-Process", "cmd", "-Verb", "RunAs"
                ], capture_output=True, check=True)
                print("💻 Command Prompt opened as Administrator")
            else:
                # Regular command prompt
                subprocess.Popen("cmd", shell=True)
                print("💻 Command Prompt opened")
            return True
        except Exception as e:
            print(f"❌ Failed to open Command Prompt: {e}")
            return False
    
    def open_powershell(self, admin: bool = False) -> bool:
        """
        Open PowerShell.
        
        Args:
            admin: Whether to open as administrator
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if admin:
                subprocess.run([
                    "powershell", "Start-Process", "powershell", "-Verb", "RunAs"
                ], capture_output=True, check=True)
                print("💻 PowerShell opened as Administrator")
            else:
                subprocess.Popen("powershell", shell=True)
                print("💻 PowerShell opened")
            return True
        except Exception as e:
            print(f"❌ Failed to open PowerShell: {e}")
            return False
    
    def open_folder(self, path: str = None) -> bool:
        """
        Open a folder in Windows Explorer.
        
        Args:
            path: Folder path to open (defaults to current directory)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if not path:
                # Open current directory
                path = os.getcwd()
            
            # Expand common shortcuts with smart interpretations
            path_shortcuts = {
                # Standard Windows folders
                "desktop": os.path.join(os.path.expanduser("~"), "Desktop"),
                "documents": os.path.join(os.path.expanduser("~"), "Documents"),
                "downloads": os.path.join(os.path.expanduser("~"), "Downloads"),
                "pictures": os.path.join(os.path.expanduser("~"), "Pictures"),
                "music": os.path.join(os.path.expanduser("~"), "Music"),
                "videos": os.path.join(os.path.expanduser("~"), "Videos"),
                
                # Alternative names for common folders
                "download": os.path.join(os.path.expanduser("~"), "Downloads"),
                "download folder": os.path.join(os.path.expanduser("~"), "Downloads"),
                "downloads folder": os.path.join(os.path.expanduser("~"), "Downloads"),
                "document": os.path.join(os.path.expanduser("~"), "Documents"),
                "documents folder": os.path.join(os.path.expanduser("~"), "Documents"),
                "gallery": os.path.join(os.path.expanduser("~"), "Pictures"),
                "photos": os.path.join(os.path.expanduser("~"), "Pictures"),
                "photo": os.path.join(os.path.expanduser("~"), "Pictures"),
                "images": os.path.join(os.path.expanduser("~"), "Pictures"),
                "picture": os.path.join(os.path.expanduser("~"), "Pictures"),
                "pictures folder": os.path.join(os.path.expanduser("~"), "Pictures"),
                
                # System locations
                "this pc": "C:\\",
                "my computer": "C:\\",
                "c drive": "C:\\",
                "c:": "C:\\",
                "root": "C:\\",
                "home": os.path.expanduser("~"),
                "user": os.path.expanduser("~"),
                "profile": os.path.expanduser("~"),
                
                # File Explorer sidebar locations (based on user's image)
                "gallery": os.path.join(os.path.expanduser("~"), "Pictures"),
                "network": "Network",
                "os": "C:\\",
                "os c": "C:\\",
                
                # Additional system folders
                "program files": "C:\\Program Files",
                "program files x86": "C:\\Program Files (x86)",
                "windows": "C:\\Windows",
                "system32": "C:\\Windows\\System32",
                "appdata": os.path.join(os.path.expanduser("~"), "AppData"),
                "roaming": os.path.join(os.path.expanduser("~"), "AppData", "Roaming"),
                "local": os.path.join(os.path.expanduser("~"), "AppData", "Local"),
                
                # Temp and current locations
                "temp": os.environ.get("TEMP", "C:\\temp"),
                "temporary": os.environ.get("TEMP", "C:\\temp"),
                "current": os.getcwd(),
                "this": os.getcwd(),
                "here": os.getcwd(),
                "working directory": os.getcwd(),
                
                # Program locations
                "program files": "C:\\Program Files",
                "programs": "C:\\Program Files",
                "apps": "C:\\Program Files",
                "applications": "C:\\Program Files",
            }
            
            # Check if it's a shortcut
            path_lower = path.lower().strip()
            if path_lower in path_shortcuts:
                path = path_shortcuts[path_lower]
            
            # Verify path exists
            if not os.path.exists(path):
                print(f"❌ Path does not exist: {path}")
                return False
            
            # Open in Explorer using Windows command
            os.startfile(path)
            print(f"📁 Opened folder: {path}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to open folder: {e}")
            return False
    
    def open_current_location(self) -> bool:
        """Open the current working directory in Explorer."""
        return self.open_folder(os.getcwd())
    
    def show_system_info(self) -> str:
        """Display system information."""
        try:
            import platform
            import psutil
            
            info = []
            info.append(f"💻 System: {platform.system()} {platform.release()}")
            info.append(f"🔧 Processor: {platform.processor()}")
            
            # Memory info
            memory = psutil.virtual_memory()
            memory_gb = memory.total / (1024**3)
            memory_used = memory.percent
            info.append(f"🧠 Memory: {memory_gb:.1f}GB ({memory_used:.1f}% used)")
            
            # Disk info
            disk = psutil.disk_usage('/')
            disk_gb = disk.total / (1024**3)
            disk_used = (disk.used / disk.total) * 100
            info.append(f"💾 Disk: {disk_gb:.1f}GB ({disk_used:.1f}% used)")
            
            # Network info
            try:
                import socket
                hostname = socket.gethostname()
                ip = socket.gethostbyname(hostname)
                info.append(f"🌐 Network: {hostname} ({ip})")
            except:
                pass
            
            system_info = "\n".join(info)
            print(system_info)
            return system_info
            
        except Exception as e:
            error_msg = f"❌ Failed to get system info: {e}"
            print(error_msg)
            return error_msg
    
    def get_current_time(self) -> str:
        """Get current time and date."""
        try:
            from datetime import datetime
            now = datetime.now()
            time_str = now.strftime("🕐 %I:%M %p, %A, %B %d, %Y")
            print(time_str)
            return time_str
        except Exception as e:
            error_msg = f"❌ Failed to get time: {e}"
            print(error_msg)
            return error_msg
    
    # ─── Feature 1: Clipboard Intelligence ────────────────────────
    
    def clipboard_read(self) -> str:
        """Read current clipboard contents."""
        try:
            import pyperclip
            text = pyperclip.paste()
            return text if text else "(clipboard is empty)"
        except ImportError:
            return "❌ `pyperclip` module not found. Please install it."
        except Exception as e:
            return f"Could not read clipboard: {e}"
    
    def clipboard_write(self, text: str) -> bool:
        """Write text to clipboard."""
        try:
            import ctypes
            
            CF_UNICODETEXT = 13
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            
            user32.OpenClipboard(0)
            try:
                user32.EmptyClipboard()
                hMem = kernel32.GlobalAlloc(0x0042, (len(text) + 1) * 2)
                pMem = kernel32.GlobalLock(hMem)
                ctypes.cdll.msvcrt.wcscpy_s(ctypes.c_wchar_p(pMem), len(text) + 1, text)
                kernel32.GlobalUnlock(hMem)
                user32.SetClipboardData(CF_UNICODETEXT, hMem)
            finally:
                user32.CloseClipboard()
            return True
        except Exception:
            return False
    
    def clipboard_paste(self) -> bool:
        """Simulate Ctrl+V to paste."""
        try:
            import pyautogui
            pyautogui.hotkey('ctrl', 'v')
            return True
        except Exception:
            return False
    
    def clipboard_copy(self) -> bool:
        """Simulate Ctrl+C to copy."""
        try:
            import pyautogui
            pyautogui.hotkey('ctrl', 'c')
            return True
        except Exception:
            return False

    # ─── Feature 2: Timers & Reminders ────────────────────────────
    
    def set_timer(self, seconds: int, label: str = "Timer") -> str:
        """Set a background timer that shows a Windows notification when done."""
        import threading
        
        def _timer_done():
            # Windows toast notification
            try:
                from ctypes import windll
                windll.user32.MessageBeep(0x00000040)  # MB_ICONINFORMATION sound
                # Use PowerShell to show toast
                ps_cmd = f'''powershell -Command "Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show('{label} is done! ({seconds}s elapsed)', 'NexusAI Timer', 'OK', 'Information')"'''
                subprocess.Popen(ps_cmd, shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
            except Exception:
                pass
        
        timer = threading.Timer(seconds, _timer_done)
        timer.daemon = True
        timer.start()
        
        if seconds >= 3600:
            time_str = f"{seconds // 3600}h {(seconds % 3600) // 60}m"
        elif seconds >= 60:
            time_str = f"{seconds // 60}m {seconds % 60}s"
        else:
            time_str = f"{seconds}s"
        
        return f"⏱️ Timer set: {label} — {time_str}. I'll notify you when it's done."
    
    def set_reminder(self, minutes: int, message: str) -> str:
        """Set a reminder that pops up after N minutes."""
        return self.set_timer(minutes * 60, f"Reminder: {message}")

    # ─── Feature 3: Screenshot ────────────────────────────────────
    
    def take_screenshot(self, save_to_desktop: bool = True) -> str:
        """Take a screenshot and save it."""
        try:
            from datetime import datetime
            from PIL import ImageGrab
            
            screenshot = ImageGrab.grab()
            
            if save_to_desktop:
                desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            else:
                desktop = os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")
                os.makedirs(desktop, exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = os.path.join(desktop, f"NexusAI_Screenshot_{timestamp}.png")
            screenshot.save(filepath)
            
            return f"📸 Screenshot saved to: {filepath}"
        except ImportError:
            return "Screenshot failed: Pillow not installed. Run: pip install Pillow"
        except Exception as e:
            return f"Screenshot failed: {e}"

    # ─── Feature 4: System Stats ──────────────────────────────────
    
    def get_battery_info(self) -> str:
        """Get battery percentage and status."""
        try:
            import psutil
            battery = psutil.sensors_battery()
            
            if not battery:
                return "No battery detected (desktop PC)."
                
            plugged = battery.power_plugged
            percent = battery.percent
            
            status = "⚡ Charging" if plugged else "🔋 On battery"
            
            # Estimate time left if on battery
            time_left = ""
            if not plugged and battery.secsleft != psutil.POWER_TIME_UNLIMITED:
                hours = battery.secsleft // 3600
                mins = (battery.secsleft % 3600) // 60
                time_left = f" ({hours}h {mins}m left)"
                
            return f"{status} — {percent}%{time_left}"
        except ImportError:
            return "❌ `psutil` module not found. Please install it."
        except Exception as e:
            return f"Could not get battery info: {e}"
    
    def get_cpu_ram_usage(self) -> str:
        """Get CPU and RAM usage."""
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            
            ram_used = round(memory.used / (1024**3), 1)
            ram_total = round(memory.total / (1024**3), 1)
            ram_percent = memory.percent
            
            return f"💻 CPU: {cpu}% | 🧠 RAM: {ram_used}GB / {ram_total}GB ({ram_percent}%)"
        except ImportError:
            return "❌ `psutil` module not found. Please install it."
        except Exception as e:
            return f"Could not get system stats: {e}"
    
    def get_ip_address(self) -> str:
        """Get local and public IP address."""
        try:
            import socket
            local_ip = socket.gethostbyname(socket.gethostname())
            
            # Try to get public IP
            try:
                import urllib.request
                public_ip = urllib.request.urlopen('https://api.ipify.org', timeout=3).read().decode()
            except Exception:
                public_ip = "unavailable"
            
            return f"🌐 Local IP: {local_ip} | Public IP: {public_ip}"
        except Exception as e:
            return f"Could not get IP: {e}"
    
    def get_disk_space(self) -> str:
        """Get disk space info for main drive."""
        try:
            import psutil
            disk = psutil.disk_usage('/')
            
            used_gb = round(disk.used / (1024**3), 1)
            total_gb = round(disk.total / (1024**3), 1)
            free_gb = round(disk.free / (1024**3), 1)
            
            return f"💾 C: {used_gb}GB used / {total_gb}GB total ({free_gb}GB free)"
        except ImportError:
            return "❌ `psutil` module not found. Please install it."
        except Exception as e:
            return f"Could not get disk space: {e}"    
    def get_wifi_name(self) -> str:
        """Get current WiFi network name."""
        try:
            result = subprocess.run(
                ['netsh', 'wlan', 'show', 'interfaces'],
                capture_output=True, text=True, timeout=5,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            for line in result.stdout.split('\n'):
                if 'SSID' in line and 'BSSID' not in line:
                    ssid = line.split(':')[1].strip()
                    if ssid:
                        return f"📶 Connected to: {ssid}"
            return "📶 Not connected to WiFi."
        except Exception as e:
            return f"Could not get WiFi info: {e}"

    # ─── Feature 5: Command History ───────────────────────────────
    
    # History stored in CommandProcessor (see command_processor.py)

    # ─── Feature 6: Custom Macros ─────────────────────────────────
    
    def _get_macros_file(self) -> str:
        """Get path to macros JSON file."""
        return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "macros.json")
    
    def save_macro(self, name: str, commands: list) -> str:
        """Save a named macro (list of commands)."""
        import json
        macros_file = self._get_macros_file()
        
        try:
            if os.path.exists(macros_file):
                with open(macros_file, 'r') as f:
                    macros = json.load(f)
            else:
                macros = {}
            
            macros[name.lower()] = commands
            
            with open(macros_file, 'w') as f:
                json.dump(macros, f, indent=2)
            
            return f"✅ Macro '{name}' saved with {len(commands)} commands."
        except Exception as e:
            return f"Failed to save macro: {e}"
    
    def get_macro(self, name: str) -> Optional[list]:
        """Get a saved macro by name."""
        import json
        macros_file = self._get_macros_file()
        
        try:
            if os.path.exists(macros_file):
                with open(macros_file, 'r') as f:
                    macros = json.load(f)
                return macros.get(name.lower())
        except Exception:
            pass
        return None
    
    def list_macros(self) -> str:
        """List all saved macros."""
        import json
        macros_file = self._get_macros_file()
        
        try:
            if os.path.exists(macros_file):
                with open(macros_file, 'r') as f:
                    macros = json.load(f)
                if macros:
                    lines = ["📋 Saved Macros:"]
                    for name, cmds in macros.items():
                        lines.append(f"  • {name}: {len(cmds)} commands — {', '.join(cmds[:3])}{'...' if len(cmds) > 3 else ''}")
                    return "\n".join(lines)
            return "No macros saved yet. Try: 'save macro morning as open chrome, open vscode, set volume to 30'"
        except Exception as e:
            return f"Could not list macros: {e}"
    
    def delete_macro(self, name: str) -> str:
        """Delete a saved macro."""
        import json
        macros_file = self._get_macros_file()
        
        try:
            if os.path.exists(macros_file):
                with open(macros_file, 'r') as f:
                    macros = json.load(f)
                if name.lower() in macros:
                    del macros[name.lower()]
                    with open(macros_file, 'w') as f:
                        json.dump(macros, f, indent=2)
                    return f"🗑️ Macro '{name}' deleted."
            return f"Macro '{name}' not found."
        except Exception as e:
            return f"Could not delete macro: {e}"

    # ─── Feature 7: File Search ───────────────────────────────────
    
    def search_files(self, query: str, max_results: int = 10) -> str:
        """Search for files in common user folders."""
        try:
            user_home = os.path.expanduser("~")
            search_dirs = [
                os.path.join(user_home, "Desktop"),
                os.path.join(user_home, "Downloads"),
                os.path.join(user_home, "Documents"),
                os.path.join(user_home, "Pictures"),
                os.path.join(user_home, "Videos"),
            ]
            
            results = []
            query_lower = query.lower()
            
            for search_dir in search_dirs:
                if not os.path.exists(search_dir):
                    continue
                for root, dirs, files in os.walk(search_dir):
                    # Skip deep recursion
                    depth = root.replace(search_dir, '').count(os.sep)
                    if depth > 3:
                        dirs.clear()
                        continue
                    for file in files:
                        if query_lower in file.lower():
                            full_path = os.path.join(root, file)
                            size = os.path.getsize(full_path)
                            size_str = f"{size / 1024:.0f} KB" if size < 1048576 else f"{size / 1048576:.1f} MB"
                            folder = os.path.basename(os.path.dirname(full_path))
                            results.append((file, folder, full_path, size_str))
                            if len(results) >= max_results:
                                break
                    if len(results) >= max_results:
                        break
                if len(results) >= max_results:
                    break
            
            if results:
                lines = [f"🔍 Found {len(results)} file(s) matching '{query}':"]
                for fname, folder, fpath, size in results:
                    lines.append(f"  📄 {fname} ({size}) — in {folder}")
                return "\n".join(lines)
            return f"No files found matching '{query}' in your user folders."
        except Exception as e:
            return f"File search error: {e}"
    
    def open_latest_download(self) -> str:
        """Open the most recently downloaded file."""
        try:
            downloads = os.path.join(os.path.expanduser("~"), "Downloads")
            files = [(f, os.path.getmtime(os.path.join(downloads, f))) 
                     for f in os.listdir(downloads) 
                     if os.path.isfile(os.path.join(downloads, f))]
            
            if not files:
                return "No files in Downloads folder."
            
            files.sort(key=lambda x: x[1], reverse=True)
            latest = files[0][0]
            full_path = os.path.join(downloads, latest)
            os.startfile(full_path)
            return f"📂 Opened latest download: {latest}"
        except Exception as e:
            return f"Could not open latest download: {e}"

    # ─── Feature 8: Weather ───────────────────────────────────────
    
    def get_weather(self, city: str = "") -> str:
        """Get current weather using wttr.in (free, no API key)."""
        try:
            import urllib.request
            import json
            
            location = city if city else ""
            url = f"https://wttr.in/{location}?format=j1"
            
            req = urllib.request.Request(url, headers={"User-Agent": "NexusAI/1.0"})
            response = urllib.request.urlopen(req, timeout=5)
            data = json.loads(response.read().decode())
            
            current = data["current_condition"][0]
            temp_c = current["temp_C"]
            feels_like = current["FeelsLikeC"]
            desc = current["weatherDesc"][0]["value"]
            humidity = current["humidity"]
            wind_kmph = current["windspeedKmph"]
            
            area = data["nearest_area"][0]
            area_name = area["areaName"][0]["value"]
            country = area["country"][0]["value"]
            
            return (
                f"🌤️ Weather in {area_name}, {country}:\n"
                f"  🌡️ {temp_c}°C (feels like {feels_like}°C)\n"
                f"  ☁️ {desc}\n"
                f"  💧 Humidity: {humidity}%\n"
                f"  💨 Wind: {wind_kmph} km/h"
            )
        except Exception as e:
            return f"Could not get weather: {e}. Try: 'weather in Mumbai'"

    # ─── Feature 11: Smart Window Snapping ────────────────────────
    
    def snap_window(self, position: str, app_name: str = None) -> str:
        """Snap a window to left/right half or fullscreen."""
        try:
            if app_name:
                # Find window by app name
                ps_find = f'''powershell -Command "
                    Add-Type @'
                    using System;
                    using System.Runtime.InteropServices;
                    public class WinSnap {{
                        [DllImport("user32.dll")] public static extern IntPtr FindWindow(string c, string t);
                        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
                    }}
'@
                    $procs = Get-Process | Where-Object {{ $_.MainWindowTitle -match '{app_name}' }}
                    if ($procs) {{ [WinSnap]::SetForegroundWindow($procs[0].MainWindowHandle) }}
                "'''
                subprocess.run(ps_find, shell=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW)
                time.sleep(0.3)
            
            import pyautogui
            
            if position == 'left':
                pyautogui.hotkey('win', 'left')
                return f"📐 Snapped {'(' + app_name + ') ' if app_name else ''}window to the left half."
            elif position == 'right':
                pyautogui.hotkey('win', 'right')
                return f"📐 Snapped {'(' + app_name + ') ' if app_name else ''}window to the right half."
            elif position == 'fullscreen' or position == 'maximize':
                pyautogui.hotkey('win', 'up')
                return f"📐 Maximized {'(' + app_name + ') ' if app_name else ''}window."
            elif position == 'minimize':
                pyautogui.hotkey('win', 'down')
                return f"📐 Minimized {'(' + app_name + ') ' if app_name else ''}window."
            else:
                return f"Unknown position: {position}. Try: left, right, fullscreen, minimize."
        except Exception as e:
            return f"Window snap failed: {e}"

    # ─── Feature 12: Text-to-Speech ───────────────────────────────
    
    def speak_text(self, text: str) -> bool:
        """Speak text aloud using Windows SAPI (built-in, no dependencies)."""
        try:
            # Clean text for speech
            clean = text.replace("📸", "").replace("🔍", "").replace("⏱️", "")
            clean = clean.replace("💻", "").replace("🧠", "").replace("🌐", "")
            clean = clean.replace("📋", "").replace("📄", "").replace("📂", "")
            clean = clean.replace("🌤️", "").replace("🌡️", "").replace("☁️", "")
            clean = clean.replace("💧", "").replace("💨", "").replace("📐", "")
            clean = clean.replace("✅", "").replace("🗑️", "").replace("💾", "")
            clean = clean.replace("📶", "").replace("⚡", "").replace("🔋", "")
            clean = clean.replace("🕐", "").replace("❌", "").strip()
            # Escape single quotes for PowerShell
            clean = clean.replace("'", "''").replace('"', "'")
            
            if not clean:
                return False
            
            # Use Windows SAPI via PowerShell (no extra dependencies)
            ps_cmd = f'''powershell -Command "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 2; $s.Speak('{clean}')"'''
            subprocess.Popen(ps_cmd, shell=True, creationflags=subprocess.CREATE_NO_WINDOW)
            return True
        except Exception:
            return False

    # ─── Original Methods ─────────────────────────────────────────
    
    def get_available_apps(self) -> Dict[str, List[str]]:
        """
        Get lists of available applications.
        
        Returns:
            Dictionary with 'openable' and 'closeable' app lists
        """
        return {
            'openable': list(self.allowed_actions.keys()),
            'closeable': list(self.closeable_apps.keys())
        }
    
    def is_app_openable(self, app_name: str) -> bool:
        """Check if an application can be opened."""
        return app_name in self.allowed_actions
    
    def is_app_closeable(self, app_name: str) -> bool:
        """Check if an application can be closed - now universal for any app."""
        critical_system_apps = ['explorer', 'winlogon', 'csrss', 'lsass', 'services', 'smss', 'system']
        return app_name.lower() not in critical_system_apps
