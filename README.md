# NEXUS AI

NEXUS AI is a Windows-first desktop assistant with command automation, package install planning, safety confirmations, macro replay, and Groq-powered assistant responses.

## What Is New

- Safer execution flow with explicit confirm or cancel for risky actions.
- Guided install workflow with package options and verification feedback.
- Terminal-style install output summary in chat responses.
- Admin install option for packages that require elevation.
- Macro replay with per-step execution trace and risky-step checkpoints.
- Better startup reliability with .env fallback loading and one-click launcher.
- GUI onboarding and settings persistence improvements.
- New web frontend matching the Nexus Pro design with chat, history, commands, settings, and terminal view.
- Local-first context memory using SQLite with JSON export and import commands.

## Core Capabilities

- Open and close apps, websites, folders, and system tools.
- System controls (volume, brightness, window management, lock screen).
- Multi-step commands (open app and type text, open multiple apps).
- Utility actions (timers, reminders, screenshots, basic system info).
- Macros (save, run, list, delete) with safety-aware execution.
- Install assistant with package-manager and website options.
- Persistent command context across restarts (local SQLite database).

## Install Assistant Flow

1. Ask for install:

```text
install vscode
```

1. Pick an option:

```text
option 1
```

1. Confirm:

```text
confirm
```

1. If elevation is required:

```text
confirm install 1 as admin
```

Notes:

- Admin mode triggers a Windows UAC prompt.
- If UAC is canceled, the install is aborted safely.
- The response includes terminal execution details (command, exit code, stdout or stderr excerpts).

## Quick Start

### Prerequisites

- Windows 10 or 11
- Python 3.10+
- Optional but recommended: local virtual environment
- Groq API key in .env as GROQ_API_KEY

### Setup

```powershell
git clone https://github.com/JoelDlima/Nexus-AI.git
cd Nexus-AI
python -m pip install -r requirements.txt
```

Create .env in project root:

```env
GROQ_API_KEY=your_groq_api_key_here
```

### Run Modes

- API server: python api_server.py
- Terminal mode: python main.py
- Python GUI mode: python jarvis_gui.py
- Web frontend mode:
  - cd frontend
  - npm install
  - npm run dev -- --host 127.0.0.1 --port 8080
- One-click launcher: start_nexusai.bat

## Local Context Memory

- Runtime memory is stored locally in `data/nexus_context.db` (SQLite).
- Schema is versioned in `sql/001_context_schema.sql` so it can be tracked in git.
- You can export and import memory from chat commands:
  - `export memory`
  - `import memory`
  - Optional path variants: `backup memory to data/my_export.json`, `restore memory from data/my_export.json`

## Project Layout

```text
NexusAI/
  api_server.py
  main.py
  jarvis_gui.py
  jarvis_bridge.py
  tray_manager.py
  start_nexusai.bat
  requirements.txt
  frontend/
    src/App.jsx
    src/main.jsx
    package.json
  src/jarvis/
    core.py
    command_processor.py
    system_actions.py
    ai_processor.py
    context_store.py
    intent_planner.py
    ai_security.py
    audio.py
    config.py
  sql/
    001_context_schema.sql
  data/
    nexus_context.db
```

## Troubleshooting

- Install failed with non-zero exit code:
  - Retry with admin mode using confirm install option as admin.
  - Check whether winget package id is valid for your machine.
- Assistant reports AI unavailable:
  - Confirm GROQ_API_KEY exists in .env.
  - Restart app after editing .env.
- GUI launches but no response:
  - Start api_server.py first and verify it is listening on 127.0.0.1:8000.

## API Endpoints

- GET /api/health
- GET /api/status
- POST /api/command
- POST /api/personality
- GET /api/commands
- GET /api/context
- POST /api/context/export
- POST /api/context/import

---

## 🛡️ Security Features

- **Prompt Injection Protection** — Blocks malicious AI prompts
- **Rate Limiting** — 20 requests/minute to prevent API abuse
- **Input Sanitization** — Filters dangerous command inputs
- **Whitelisted System Actions** — Only safe operations allowed

---

## 🛠️ Tech Stack

| Component | Technology                            |
| --------- | ------------------------------------- |
| Backend   | Python 3.10+, FastAPI, Uvicorn        |
| AI        | Groq SDK (Llama 3.3 70B)              |
| Frontend  | React, Vite, JavaScript               |
| Voice     | Web Speech API (browser)              |
| Desktop   | Tauri v2 (Rust)                       |
| System    | PowerShell, WMI, PyAutoGUI, SAPI      |

---

## 📝 License

This project is licensed under the MIT License — see [LICENSE.txt](LICENSE.txt) for details.

---

**Built with ❤️** ⚡

_"Sometimes you gotta run before you can walk."_ — Tony Stark
