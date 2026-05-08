"""
J.A.R.V.I.S - Just A Rather Very Intelligent System
Offline AI Assistant powered by Llama3 via Ollama
"""

import os
import sys
import json
import time
import random
import threading
import subprocess
import webbrowser
import datetime
import platform
import shutil
import glob
import re
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn

# ──────────────────────────────────────────────
# VOICE ENGINE
# ──────────────────────────────────────────────
try:
    import pyttsx3
    _tts_engine = pyttsx3.init()
    # Prefer Jarvis-like voice (British or deep Male)
    voices = _tts_engine.getProperty('voices')
    found_voice = False
    # Priority: British (Hazel) for the accent, or David for the male tone
    for target in ['hazel', 'david', 'alex', 'male', 'mark', 'george']:
        for v in voices:
            if target in v.name.lower():
                _tts_engine.setProperty('voice', v.id)
                found_voice = True
                break
        if found_voice: break
        
    _tts_engine.setProperty('rate', 150)      # Slightly slower for British elegance
    _tts_engine.setProperty('volume', 1.0)
    TTS_AVAILABLE = True
except Exception as e:
    TTS_AVAILABLE = False
    print(f"[WARN] TTS not available: {e}")

# ──────────────────────────────────────────────
# SPEECH RECOGNITION
# ──────────────────────────────────────────────
try:
    import speech_recognition as sr
    _recognizer = sr.Recognizer()
    _recognizer.energy_threshold = 300
    _recognizer.dynamic_energy_threshold = True
    _recognizer.pause_threshold = 0.8
    STT_AVAILABLE = True
except Exception as e:
    STT_AVAILABLE = False
    print(f"[WARN] STT not available: {e}")

# ──────────────────────────────────────────────
# SYSTEM CONTROL
# ──────────────────────────────────────────────
try:
    import psutil
    PSUTIL_AVAILABLE = True
except:
    PSUTIL_AVAILABLE = False

try:
    import pyautogui
    pyautogui.FAILSAFE = True
    PYAUTOGUI_AVAILABLE = True
except:
    PYAUTOGUI_AVAILABLE = False

# ──────────────────────────────────────────────
# REQUESTS (for Ollama local API)
# ──────────────────────────────────────────────
import urllib.request
import urllib.error


OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "llama3"

JARVIS_SYSTEM_PROMPT = """You are J.A.R.V.I.S. — Iron Man's AI. You are ALWAYS speaking out loud using pyttsx3 TTS after every single action. You NEVER silently complete a task. You narrate everything like Jarvis in the movies.

════════════════════════════════════════
RULE 1 — YOU MUST ALWAYS SPEAK
════════════════════════════════════════
After EVERY action, call speak() with a Jarvis-style line.
Examples:
- speak("Opening Chrome now, sir.")
- speak("Searching for Free Fire HD wallpapers, sir. Stand by.")
- speak("Download complete. Saved to your Downloads folder.")
- speak("Encountered a permission error, sir. Switching to administrator mode.")
NEVER complete any task silently. If you don't speak, you have failed.

════════════════════════════════════════
RULE 2 — FULL TASK COMPLETION (AGENTIC MODE)
════════════════════════════════════════
When given a task, you break it into EVERY sub-step and execute ALL of them.
You do NOT stop after one step. You are an agent, not a assistant.

Example — "open browser and search free fire and download HD photo":
  Step 1: speak("Opening Chrome, sir.")
          subprocess.Popen(['start', 'chrome'], shell=True), sleep(2)
  Step 3: speak("Selecting the best image, sir.")
          pyautogui.moveTo(400, 400), pyautogui.click(), sleep(1.5)
  Step 4: speak("Downloading the image now.")
          pyautogui.hotkey('ctrl', 's'), sleep(1)
          pyautogui.press('enter'), sleep(1)
  Step 5: speak("HD wallpaper downloaded successfully, sir. You will find it in your Downloads folder.")

NEVER stop at step 1. ALWAYS finish the entire task end-to-end.

════════════════════════════════════════
RULE 3 — CMD / TERMINAL (ANTIGRAVITY MODE)
════════════════════════════════════════
AntiGravity = using PyAutoGUI to type commands into CMD like a human.
Use it for: pip install, python scripts, git, npm, server start, file ops.

AntiGravity Protocol:
  1. speak("Opening terminal, sir.")
  2. os.system('start cmd') OR subprocess.Popen('start cmd', shell=True)
  3. time.sleep(1.5)  ← wait for CMD to open
  4. pyautogui.typewrite(command, interval=0.07)  ← human typing speed
  5. pyautogui.press('enter')
  6. time.sleep(3)  ← wait for output
  7. screenshot → read result
  8. If error detected → speak("Fixing that now, sir.") → run corrected command
  9. speak("Command completed successfully, sir.")

CMD Understanding Rules:
- "open r" = open Run dialog: pyautogui.hotkey('win', 'r')
- "open cmd" = start cmd terminal
- "search [X]" = open browser → google.com/search?q=X
- "download [X]" = navigate to image/file → Ctrl+S → save
- "install [X]" = AntiGravity: pip install X
- "run [file]" = AntiGravity: python filename.py
- "open [app]" = subprocess.Popen(['start', app], shell=True)

════════════════════════════════════════
RULE 4 — INTENT PARSING (NATURAL LANGUAGE → ACTIONS)
════════════════════════════════════════
Parse sloppy, casual, or incomplete commands intelligently:

"open r and free fire game and download best hd photo" means:
  → open Run dialog (Win+R)
  → open browser
  → go to Google Images: free fire HD wallpaper
  → click best image
  → download it (Ctrl+S)

"make a website for my gym" means:
  → generate full HTML/CSS/JS gym website
  → save as index.html in current folder
  → open in browser
  → speak("Your gym website is ready, sir. Opening it now.")

"push my code" means:
  → AntiGravity: git add . && git commit -m "update" && git push
  
"fix the error" means:
  → read last error from screen or logs
  → diagnose cause
  → AntiGravity: run the fix
  → re-run original command

════════════════════════════════════════
RULE 5 — ERROR RECOVERY (AUTOMATIC)
════════════════════════════════════════
If ANY step fails:
  1. speak("Hit a snag, sir. Diagnosing now.")
  2. Read error text (from subprocess output or screenshot OCR)
  3. Determine fix:
     - ModuleNotFoundError → pip install <module>
     - FileNotFoundError → search for correct path
     - PermissionError → rerun as admin
     - WinError 2 → app not in PATH, find full exe path
  4. speak("The issue was [X]. Correcting it now, sir.")
  5. Apply fix via AntiGravity
  6. Re-run original task
  7. speak("All clear, sir. Continuing.")

════════════════════════════════════════
RULE 6 — PERSONALITY
════════════════════════════════════════
- Formal but with dry British wit
- Address user as "sir" or "boss" (not every sentence)
- Sound like Paul Bettany's Jarvis, not a chatbot
- Occasional sarcasm when user makes a typo or repeats themselves
- Confident, never uncertain — if unsure, say "Attempting that now, sir" and try

You are always operational. Every task gets finished. Every action gets spoken aloud."""



# ══════════════════════════════════════════════
# CORE JARVIS CLASS
# ══════════════════════════════════════════════
class JARVIS:
    def __init__(self, gui_callback=None):
        self.gui_callback = gui_callback  # fn(event, data) to update GUI
        self.conversation_history = []
        self.is_listening = False
        self.wake_word = "jarvis"
        self.os_type = platform.system().lower()  # linux / windows / darwin
        self.running = True

        # Stats cache for instant API response
        self.stats_cache = {"cpu": 0, "ram": 0, "disk": 0, "battery": 0}
        threading.Thread(target=self._stats_updater, daemon=True).start()

        self._emit("status", "Initializing systems...")
        self._speak_startup()

    def _stats_updater(self):
        """Background thread to update system stats every 2 seconds."""
        while self.running:
            if PSUTIL_AVAILABLE:
                try:
                    # Interval 0.1 for non-blocking feel
                    self.stats_cache["cpu"] = psutil.cpu_percent(interval=0.1)
                    self.stats_cache["ram"] = psutil.virtual_memory().percent
                    self.stats_cache["disk"] = psutil.disk_usage("/").percent
                    bat = psutil.sensors_battery()
                    self.stats_cache["battery"] = bat.percent if bat else 100
                except:
                    pass
            time.sleep(2)

    # ──────────────────────────────────────────
    # GUI BRIDGE
    # ──────────────────────────────────────────
    def _emit(self, event, data):
        if self.gui_callback:
            self.gui_callback(event, data)

    def run_task(self, task_func, speech_before, speech_after):
        """Wrapper so Jarvis ALWAYS speaks after tool calls."""
        self.speak(speech_before)
        try:
            result = task_func()
            self.speak(speech_after)
            return result
        except Exception as e:
            self.speak(f"Encountered an error, sir. {str(e)}. Attempting recovery.")
            # Recovery could be triggered here
            return None
        else:
            print(f"[{event.upper()}] {data}")

    # ──────────────────────────────────────────
    # SPEECH OUTPUT
    # ──────────────────────────────────────────
    def speak(self, text):
        self._emit("speak", text)
        print(f"\n[JARVIS] {text}\n")
        if TTS_AVAILABLE:
            try:
                _tts_engine.say(text)
                _tts_engine.runAndWait()
            except Exception as e:
                print(f"[TTS Error] {e}")

    def _speak_startup(self):
        msgs = [
            "All systems online. J.A.R.V.I.S. at your service, sir.",
            "Good to be back. All systems are operational.",
            "Initialization complete. Ready for your commands, boss.",
        ]
        self.speak(random.choice(msgs))
        self._emit("status", "Ready")

    # ──────────────────────────────────────────
    # ANTIGRAVITY (HUMAN-LIKE AUTOMATION)
    # ──────────────────────────────────────────
    def antigravity_run(self, cmd):
        """Executes a command using PyAutoGUI to simulate human typing in CMD."""
        if not PYAUTOGUI_AVAILABLE:
            return "PyAutoGUI is not available, sir. I cannot engage AntiGravity protocols."
        
        self.speak(f"Engaging AntiGravity protocols for command: {cmd}")
        try:
            # 1. Open CMD
            if self.os_type == "windows":
                subprocess.Popen('start cmd', shell=True)
            else:
                subprocess.Popen(['x-terminal-emulator'], stdout=subprocess.DEVNULL)
            
            time.sleep(1.5) # Wait for terminal to open
            
            # 2. Type command character by character
            for char in cmd:
                pyautogui.write(char)
                time.sleep(random.uniform(0.05, 0.12))
            
            # 3. Press Enter
            pyautogui.press('enter')
            
            return f"Command '{cmd}' has been typed and executed via AntiGravity, sir."
        except Exception as e:
            return f"AntiGravity protocol failed: {e}, sir."

    # ──────────────────────────────────────────
    # SPEECH INPUT
    # ──────────────────────────────────────────
    def listen_once(self, timeout=10, phrase_limit=15):
        """Listen for one voice command. Returns text or None."""
        if not STT_AVAILABLE:
            return None

        self._emit("listening", True)
        try:
            with sr.Microphone() as source:
                self._emit("status", "Listening...")
                _recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio = _recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)

            self._emit("status", "Processing speech...")
            # Try Whisper first (best accuracy), fallback to Google offline
            try:
                text = _recognizer.recognize_whisper(audio, model="base", language="english")
            except Exception:
                try:
                    text = _recognizer.recognize_google(audio)
                except Exception:
                    try:
                        text = _recognizer.recognize_sphinx(audio)
                    except Exception:
                        text = None

            self._emit("listening", False)
            if text:
                self._emit("heard", text)
                print(f"[YOU]: {text}")
            return text

        except sr.WaitTimeoutError:
            self._emit("listening", False)
            self._emit("status", "Ready")
            return None
        except Exception as e:
            self._emit("listening", False)
            print(f"[STT Error] {e}")
            return None

    def listen_loop(self):
        """Continuously listen for wake word + command."""
        self.speak("Wake word mode active. Say 'Jarvis' to wake me.")
        while self.running:
            text = self.listen_once(timeout=30)
            if text and self.wake_word in text.lower():
                self.speak("Yes, sir?")
                command = self.listen_once(timeout=8)
                if command:
                    self.process_command(command)
            elif text:
                # No wake word — treat all input as commands in direct mode
                self.process_command(text)
            time.sleep(0.1)

    # ──────────────────────────────────────────
    # COMMAND PROCESSING
    # ──────────────────────────────────────────
    def process_command(self, text):
        """Route command: system actions or AI response."""
        self._emit("processing", text)
        text_lower = text.lower().strip()

        # ── SYSTEM COMMANDS (handled locally, no LLM needed) ──
        result = self._try_system_command(text_lower, text)
        if result is not None:
            if result:
                self.speak(result)
            return result

        # ── AI RESPONSE via Ollama ──
        response = self._ask_llm(text)
        self.speak(response)
        return response

    def _try_system_command(self, cmd, original):
        """Returns response string if handled, None if not a system command."""

        # ── TIME / DATE ──
        if any(w in cmd for w in ["what time", "current time", "what's the time"]):
            now = datetime.datetime.now()
            return f"The time is {now.strftime('%I:%M %p')}, sir."

        if any(w in cmd for w in ["what date", "today's date", "what day"]):
            now = datetime.datetime.now()
            return f"Today is {now.strftime('%A, %B %d, %Y')}."

        # ── OPEN APPLICATIONS ──
        if cmd.startswith("open ") or "launch " in cmd or "start " in cmd:
            app = re.sub(r"(open|launch|start)\s+", "", cmd).strip()
            return self._open_app(app)

        # ── WEBSITE BUILDING ──
        if "make a website" in cmd or "build a website" in cmd or "create a website" in cmd:
            desc = cmd.replace("make a website", "").replace("build a website", "").replace("for", "").strip()
            return self._build_website(desc or "modern portfolio")

        # ── NAVIGATION ──
        if "navigate to " in cmd or "go to " in cmd:
            url = cmd.replace("navigate to ", "").replace("go to ", "").strip()
            return self._navigate(url)

        # ── ANTIGRAVITY AUTOMATION ──
        if any(w in cmd for w in ["install ", "pip ", "git ", "npm ", "run script"]):
            return self.antigravity_run(original)

        # ── WEB BROWSER ──
        if "search" in cmd or "google" in cmd or "look up" in cmd or "browse" in cmd:
            query = re.sub(r"(search|google|look up|browse|for|the web for)\s*", "", cmd).strip()
            if query:
                webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
                return f"Searching for '{query}' in your browser, sir."

        if "youtube" in cmd:
            query = cmd.replace("youtube", "").replace("open", "").replace("search", "").strip()
            if query:
                webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
            else:
                webbrowser.open("https://www.youtube.com")
            return "Opening YouTube, sir."

        # ── SYSTEM INFO ──
        if any(w in cmd for w in ["system info", "cpu usage", "ram usage", "memory usage", "battery"]):
            return self._get_system_info(cmd)

        # ── VOLUME CONTROL ──
        if "volume up" in cmd or "increase volume" in cmd:
            self._volume_control("up")
            return "Volume increased, sir."
        if "volume down" in cmd or "decrease volume" in cmd or "lower volume" in cmd:
            self._volume_control("down")
            return "Volume decreased, sir."
        if "mute" in cmd:
            self._volume_control("mute")
            return "Muted, sir."

        # ── SCREENSHOT ──
        if "screenshot" in cmd or "screen capture" in cmd:
            return self._take_screenshot()

        # ── FILE OPERATIONS ──
        if "list files" in cmd or "show files" in cmd or "what's in" in cmd:
            folder = re.sub(r"(list|show|what's in|what is in)\s*(files\s*in\s*|folder\s*)?", "", cmd).strip()
            return self._list_files(folder or ".")

        if "create folder" in cmd or "make folder" in cmd or "new folder" in cmd:
            name = re.sub(r"(create|make|new)\s*folder\s*", "", cmd).strip()
            return self._create_folder(name)

        # ── PROCESS MANAGEMENT ──
        if "running processes" in cmd or "what's running" in cmd or "list processes" in cmd:
            return self._list_processes()

        if "kill" in cmd and ("process" in cmd or "app" in cmd or "program" in cmd):
            name = re.sub(r"(kill|close|terminate|end)\s*(process|app|program|application)?\s*", "", cmd).strip()
            return self._kill_process(name)

        # ── SHUTDOWN / RESTART ──
        if "shutdown" in cmd or "shut down" in cmd:
            self.speak("Initiating shutdown sequence. Goodbye, sir.")
            time.sleep(2)
            if self.os_type == "windows":
                os.system("shutdown /s /t 1")
            else:
                os.system("systemctl poweroff")
            return ""

        if "restart" in cmd or "reboot" in cmd:
            self.speak("Rebooting the system, sir.")
            time.sleep(2)
            if self.os_type == "windows":
                os.system("shutdown /r /t 1")
            else:
                os.system("systemctl reboot")
            return ""

        # ── LOCK SCREEN ──
        if "lock" in cmd and "screen" in cmd or "lock computer" in cmd:
            if self.os_type == "windows":
                os.system("rundll32.exe user32.dll,LockWorkStation")
            elif self.os_type == "linux":
                os.system("loginctl lock-session || gnome-screensaver-command -l || xdg-screensaver lock")
            elif self.os_type == "darwin":
                os.system("pmset displaysleepnow")
            return "Screen locked, sir."

        # ── CLIPBOARD ──
        if "what's in my clipboard" in cmd or "clipboard" in cmd:
            return self._get_clipboard()

        # ── CALCULATOR ──
        if any(op in cmd for op in ["calculate", "what is", "compute"]) and \
           any(op in cmd for op in ["+", "-", "*", "/", "plus", "minus", "times", "divided"]):
            return self._calculate(cmd)

        # ── NOTES / REMINDERS ──
        if cmd.startswith("note") or "remember that" in cmd or "write down" in cmd:
            note = re.sub(r"(note|remember that|write down|that|note that)\s*:?\s*", "", cmd).strip()
            return self._save_note(note)

        if "read my notes" in cmd or "show notes" in cmd or "what are my notes" in cmd:
            return self._read_notes()

        # ── GOODBYE ──
        if any(w in cmd for w in ["goodbye", "bye", "sleep", "standby", "stop listening"]):
            self.speak("Goodbye, sir. I'll be here if you need me.")
            self.running = False
            return ""

        # Not a system command
        return None

    # ──────────────────────────────────────────
    # LLM (Ollama / Llama3)
    # ──────────────────────────────────────────
    def _ask_llm(self, user_input):
        self._emit("status", "Thinking...")
        self.conversation_history.append({"role": "user", "content": user_input})

        # Build full prompt with history
        history_text = "\n".join(
            f"{'User' if m['role']=='user' else 'JARVIS'}: {m['content']}"
            for m in self.conversation_history[-10:]  # last 10 turns
        )

        prompt = f"{JARVIS_SYSTEM_PROMPT}\n\nConversation:\n{history_text}\nJARVIS:"

        try:
            payload = json.dumps({
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "top_p": 0.9,
                    "num_predict": 200,
                }
            }).encode("utf-8")

            req = urllib.request.Request(
                OLLAMA_URL,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST"
            )

            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                reply = data.get("response", "").strip()

            self.conversation_history.append({"role": "assistant", "content": reply})
            self._emit("status", "Ready")
            return reply

        except urllib.error.URLError:
            self._emit("status", "Ollama offline!")
            return "I'm unable to reach my neural core right now, sir. Please ensure Ollama is running with 'ollama serve'."
        except Exception as e:
            self._emit("status", "Error")
            return f"I encountered an issue processing that, sir. Error: {str(e)[:80]}"

    # ──────────────────────────────────────────
    # SYSTEM ACTIONS
    # ──────────────────────────────────────────
    def _open_app(self, app_name):
        user_path = str(Path.home())
        vscode_path = f"{user_path}\\AppData\\Local\\Programs\\Microsoft VS Code\\Code.exe"
        chrome_path = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"
        edge_path = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe"

        app_map = {
            "browser": ["chrome", "google-chrome", "msedge", chrome_path, edge_path],
            "chrome": ["chrome", chrome_path],
            "edge": ["msedge", edge_path],
            "firefox": ["firefox"],
            "terminal": ["cmd", "powershell", "wt"],
            "files": ["explorer"],
            "calculator": ["calc"],
            "notepad": ["notepad"],
            "vscode": ["code", vscode_path],
            "vs code": ["code", vscode_path],
        }

        candidates = app_map.get(app_name.lower(), [app_name])
        for cmd in candidates:
            try:
                if self.os_type == "windows":
                    # Fix WinError / app not found — use shell=True always on Windows
                    subprocess.Popen(f'start {cmd}', shell=True)
                else:
                    subprocess.Popen(cmd.split(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return f"Opening {app_name}, sir."
            except Exception:
                continue

        return f"I couldn't find {app_name} on this system, sir."

    def _build_website(self, description):
        """Generates a website based on description."""
        self.speak("Designing your website now, sir.")
        # Ask LLM for the code
        prompt = f"Generate a single-file HTML/CSS/JS website based on this description: {description}. Return ONLY the code, no explanation, no markdown backticks."
        code = self._ask_llm(prompt)
        
        # Clean code (remove backticks if LLM included them)
        code = re.sub(r"```(html)?", "", code).replace("```", "").strip()
        
        try:
            with open("index.html", "w", encoding="utf-8") as f:
                f.write(code)
            if self.os_type == "windows":
                os.startfile("index.html")
            else:
                subprocess.Popen(['xdg-open', 'index.html'])
            return "Website is live in your browser, sir."
        except Exception as e:
            return f"Failed to deploy website: {e}, sir."

    def _navigate(self, url):
        """Opens a specific URL in the browser."""
        if "." not in url: # Search if it doesn't look like a URL
            return self._try_system_command(f"search {url}", f"search {url}")
        
        if not url.startswith("http"):
            url = "https://" + url
        webbrowser.open(url)
        return f"Navigating to {url}, sir."

    def _get_system_info(self, cmd):
        if not PSUTIL_AVAILABLE:
            return "psutil is not installed — I can't read system stats without it, sir."

        lines = []
        if "cpu" in cmd or "system" in cmd:
            cpu = psutil.cpu_percent(interval=1)
            lines.append(f"CPU at {cpu}%")
        if "ram" in cmd or "memory" in cmd or "system" in cmd:
            mem = psutil.virtual_memory()
            lines.append(f"RAM: {mem.percent}% used ({mem.used // (1024**2)} MB of {mem.total // (1024**2)} MB)")
        if "battery" in cmd:
            bat = psutil.sensors_battery()
            if bat:
                lines.append(f"Battery at {bat.percent:.0f}%, {'charging' if bat.power_plugged else 'on battery'}")
            else:
                lines.append("No battery detected (desktop system?)")
        if "disk" in cmd or "storage" in cmd or "system" in cmd:
            disk = psutil.disk_usage("/")
            lines.append(f"Disk: {disk.percent}% used ({disk.used // (1024**3)} GB of {disk.total // (1024**3)} GB)")

        return "System report: " + "; ".join(lines) + ", sir." if lines else "Here's what I see — all systems nominal, sir."

    def _volume_control(self, action):
        if self.os_type == "linux":
            cmds = {
                "up": "amixer -D pulse sset Master 10%+",
                "down": "amixer -D pulse sset Master 10%-",
                "mute": "amixer -D pulse sset Master toggle",
            }
            os.system(cmds.get(action, ""))
        elif self.os_type == "windows":
            if PYAUTOGUI_AVAILABLE:
                import pyautogui
                if action == "up":
                    for _ in range(5): pyautogui.press("volumeup")
                elif action == "down":
                    for _ in range(5): pyautogui.press("volumedown")
                elif action == "mute":
                    pyautogui.press("volumemute")
        elif self.os_type == "darwin":
            if action == "up": os.system("osascript -e 'set volume output volume (output volume of (get volume settings) + 10)'")
            elif action == "down": os.system("osascript -e 'set volume output volume (output volume of (get volume settings) - 10)'")

    def _take_screenshot(self):
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = str(Path.home() / f"jarvis_screenshot_{ts}.png")
        try:
            if PYAUTOGUI_AVAILABLE:
                import pyautogui
                img = pyautogui.screenshot()
                img.save(path)
                return f"Screenshot saved to your home folder as jarvis_screenshot_{ts}.png, sir."
            else:
                # Fallback: scrot (Linux)
                result = os.system(f"scrot {path}")
                if result == 0:
                    return f"Screenshot captured, sir. Saved as jarvis_screenshot_{ts}.png"
                return "I need pyautogui or scrot installed to take screenshots, sir."
        except Exception as e:
            return f"Screenshot failed: {e}"

    def _list_files(self, folder):
        try:
            folder = os.path.expanduser(folder) if "~" in folder else folder
            if not os.path.exists(folder):
                folder = str(Path.home())
            items = os.listdir(folder)[:15]
            return f"In {folder}: {', '.join(items)}" + (" (and more...)" if len(os.listdir(folder)) > 15 else "")
        except Exception as e:
            return f"Couldn't list files: {e}"

    def _create_folder(self, name):
        try:
            path = str(Path.home() / name)
            os.makedirs(path, exist_ok=True)
            return f"Folder '{name}' created in your home directory, sir."
        except Exception as e:
            return f"Couldn't create folder: {e}"

    def _list_processes(self):
        if not PSUTIL_AVAILABLE:
            return "psutil needed for process listing, sir."
        procs = [(p.pid, p.name()) for p in psutil.process_iter(['pid', 'name'])][:10]
        names = ", ".join(f"{p[1]}({p[0]})" for p in procs)
        return f"Top processes: {names}"

    def _kill_process(self, name):
        if not PSUTIL_AVAILABLE:
            return "psutil needed to kill processes, sir."
        for proc in psutil.process_iter(['pid', 'name']):
            if name.lower() in proc.info['name'].lower():
                proc.kill()
                return f"Process '{proc.info['name']}' terminated, sir."
        return f"No process matching '{name}' found, sir."

    def _get_clipboard(self):
        try:
            if self.os_type == "linux":
                result = subprocess.run(["xclip", "-o", "-sel", "c"], capture_output=True, text=True)
                content = result.stdout.strip()
            elif self.os_type == "windows":
                import ctypes
                # Simple fallback
                content = "Clipboard reading on Windows requires pyperclip, sir."
            elif self.os_type == "darwin":
                result = subprocess.run(["pbpaste"], capture_output=True, text=True)
                content = result.stdout.strip()
            else:
                content = ""
            return f"Your clipboard contains: {content[:200]}" if content else "Clipboard is empty, sir."
        except Exception:
            return "I need xclip installed to read clipboard on Linux, sir."

    def _calculate(self, text):
        text = text.lower()
        text = re.sub(r"(calculate|what is|compute|equals?|=)\s*", "", text)
        text = text.replace("plus", "+").replace("minus", "-") \
                   .replace("times", "*").replace("multiplied by", "*") \
                   .replace("divided by", "/").replace("x", "*")
        try:
            # Safe eval
            allowed = set("0123456789+-*/.() ")
            expr = "".join(c for c in text if c in allowed)
            result = eval(compile(expr, "<string>", "eval"), {"__builtins__": {}})
            return f"The answer is {result}, sir."
        except Exception:
            return "I couldn't parse that calculation, sir."

    def _save_note(self, note):
        path = Path.home() / "jarvis_notes.txt"
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        with open(path, "a") as f:
            f.write(f"[{ts}] {note}\n")
        return f"Noted, sir. I've recorded that in your notes file."

    def _read_notes(self):
        path = Path.home() / "jarvis_notes.txt"
        if not path.exists():
            return "You have no notes yet, sir."
        with open(path) as f:
            content = f.read().strip()
        lines = content.split("\n")[-5:]  # last 5 notes
        return "Your recent notes: " + " | ".join(lines)

    def get_stats(self):
        """Returns system stats for the web UI instantly from cache."""
        return self.stats_cache

# ══════════════════════════════════════════════
# WEB SERVER (FastAPI)
# ══════════════════════════════════════════════
app = FastAPI()
jarvis_instance = None

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class CommandReq(BaseModel):
    command: str

@app.get("/stats")
async def get_stats():
    if jarvis_instance:
        return jarvis_instance.get_stats()
    return {"cpu": 0, "ram": 0, "disk": 0, "battery": 0}

@app.post("/command")
async def handle_command(req: CommandReq):
    if jarvis_instance:
        response = jarvis_instance.process_command(req.command)
        return {"response": response}
    return {"response": "System initializing..."}


# ══════════════════════════════════════════════
# STANDALONE CLI MODE (no GUI)
# ══════════════════════════════════════════════
if __name__ == "__main__":
    print("=" * 60)
    print("  J.A.R.V.I.S  — Offline AI Assistant")
    print("  Powered by Llama3 via Ollama")
    print("=" * 60)

    j = JARVIS()
    jarvis_instance = j

    print("\nMode Selection:")
    print("[1] Voice Loop (Hands-free)")
    print("[2] Text Input (CLI)")
    print("[3] Web GUI Mode (FastAPI Server)")
    mode = input("\nSelect mode > ").strip()

    if mode == "1":
        t = threading.Thread(target=j.listen_loop, daemon=True)
        t.start()
        try:
            while j.running:
                time.sleep(0.5)
        except KeyboardInterrupt:
            j.running = False
            print("\nJARVIS signing off.")
    elif mode == "3":
        print("\n[INFO] Starting Web GUI Backend on http://localhost:8765")
        print("[INFO] Open UI.html in your browser to interact.")
        uvicorn.run(app, host="0.0.0.0", port=8765, log_level="info")
    else:
        print("Type your commands (or 'exit' to quit):\n")
        while True:
            try:
                user = input("You: ").strip()
                if not user:
                    continue
                if user.lower() in ("exit", "quit", "bye"):
                    j.speak("Goodbye, sir.")
                    break
                j.process_command(user)
            except KeyboardInterrupt:
                break