# NexusAI Master Onboarding Guide

## 1) Purpose Of This Document

This file is a complete handoff for a brand-new coding agent.
It explains what this project is, how it runs, where every important file lives, why each part exists, how data flows, and what is currently done versus pending.

Primary goals:
- Accelerate ramp-up for a new agent with minimal guesswork.
- Document architecture, runtime modes, API contracts, and safety model.
- Capture current implementation state, verification state, and technical debt.

## 2) Project Snapshot

Name: NexusAI
Version: 2.0.0
Platform priority: Windows 10/11
Core idea: Local desktop AI assistant with command automation, install planning, safety confirmations, macro execution, and optional Groq AI interpretation.

Main surfaces:
- Terminal assistant mode
- FastAPI backend server mode
- Python GUI mode
- React web frontend mode
- Tray integration mode

## 3) Current High-Level Status

Implemented and validated in this session:
- Local context memory foundation (SQLite + schema + import/export).
- AI-first structured intent planning path before regex fallback.
- Context API endpoints in backend.
- README updated for context architecture and endpoints.
- Regressions repeatedly passed via verify_features.py (21/21).
- Frontend build succeeds.
- Python compile checks succeeded.

Known open gaps:
- Runtime database file data/nexus_context.db is currently present/tracked with real runtime data.
- No real pytest unit/integration suite discovered (pytest returns no tests).
- command_processor.py and system_actions.py are large and should be modularized.

## 4) Repository Layout (What/Why/Where)

Root files and folders:

- .env
  - Local runtime secrets and environment values (for development only).
- .env.example
  - Template for required environment variables.
- .gitignore
  - Git ignore rules. Should include local/runtime artifacts.
- api_server.py
  - FastAPI HTTP backend entrypoint.
  - Exposes command execution and assistant configuration endpoints.
- main.py
  - Terminal CLI entrypoint for interactive assistant usage.
- jarvis_gui.py
  - Python GUI client.
- jarvis_bridge.py
  - Bridge utilities connecting GUI/client logic to backend assistant calls.
- jarvis_gui_settings.json
  - GUI setting persistence.
- tray_manager.py
  - System tray integration and related UI control actions.
- start_nexusai.bat
  - One-click launcher on Windows.
- verify_features.py
  - Integration-style feature verification script (current primary regression check).
- requirements.txt
  - Python dependencies.
- README.md
  - Main project documentation and usage instructions.
- LICENSE.txt
  - MIT license.
- macros.json
  - Macro storage file used by macro features.
- logs/
  - Runtime logs (backend/frontend/webui/etc.).
- icons/
  - App and UI icon assets.
- data/
  - Local runtime data folder.
  - Includes SQLite context database and .gitkeep.
- sql/
  - Database schema migration/init SQL files.
- src/
  - Python package source code for core assistant behavior.
- frontend/
  - React + Vite web frontend.
- .venv/, node_modules/, dist/, __pycache__/, .pytest_cache/
  - Environment/build/cache artifacts.

## 5) Source Module Map (src/jarvis)

### src/jarvis/__init__.py
- Exports public package API:
  - JarvisAssistant
  - PERSONALITIES and config constants
  - AudioSystem, AIProcessor, CommandProcessor, SystemActions
- Defines package metadata (__version__, __author__).

### src/jarvis/core.py
- Defines JarvisAssistant orchestrator class.
- Responsibilities:
  - Initialize audio subsystem.
  - Initialize AI subsystem if enabled and key exists.
  - Initialize command processor.
  - Run interaction loop in terminal mode.
  - Expose process_text_command and system info reporting.

### src/jarvis/audio.py
- Audio input/output integration layer.
- Handles speech recognition availability checks and speaking/listening wrappers.
- Current behavior: TTS pathway is limited/disabled in practical runtime.

### src/jarvis/ai_processor.py
- AI integration with Groq.
- Responsibilities:
  - Interpret natural language into normalized command forms.
  - Generate structured intent plans (JSON extraction/parsing path).
  - Personality-driven responses for chat scenarios.
- New architecture direction:
  - IntentPlan-first flow with confidence gating.

### src/jarvis/ai_security.py
- Input and prompt safety checks.
- Contains anti-injection heuristics, suspicious keyword scanning, and other guardrails.

### src/jarvis/config.py
- Project constants and static configuration sets:
  - Personality definitions
  - App allowlists/close lists
  - Command mappings and defaults

### src/jarvis/intent_planner.py
- Introduces IntentPlan dataclass/structure.
- Provides normalized AI plan schema used before legacy routing.
- Key fields include intent type, payload, target app/platform, normalized command, confidence, and reasoning.

### src/jarvis/context_store.py
- Local SQLite persistence layer.
- Responsibilities:
  - Save conversation turns.
  - Load recent turns for context.
  - Save/load preferences.
  - Export/import context as JSON backups.

### src/jarvis/system_actions.py
- Large module with side-effect execution actions.
- Handles app launch/close, system controls, utility tasks, macros, media workflows, and install execution support.
- Includes Windows-specific process and shell integrations.

### src/jarvis/command_processor.py
- Main command router and stateful orchestrator.
- Current execution pipeline:
  1. Normalize incoming input.
  2. Resolve pending confirmation/cancel/install/macro/play/write follow-up states.
  3. AI structured intent plan attempt (if AI available).
  4. Confidence-gated plan application.
  5. AI interpretation fallback (for command-like input).
  6. Regex/heuristic route fallback.
  7. Save response/history/context.
- Tracks:
  - command history
  - in-memory conversation context
  - pending state machines
  - TTS toggle flag

## 6) API Server Contract (api_server.py)

Primary REST endpoints:
- GET /api/health
  - Health probe for service reachability.
- GET /api/status
  - Runtime state metadata.
- POST /api/command
  - Main endpoint to process user commands.
- POST /api/personality
  - Change active assistant personality.
- GET /api/commands
  - List/describe command capabilities.
- GET /api/context
  - Context summary metadata.
- POST /api/context/export
  - Export context store to JSON file.
- POST /api/context/import
  - Import context JSON into local DB.

CORS policy currently permits local frontend origins plus Tauri origins.

Speech state support:
- Backend maintains a speech recognition state object with thread-driven mic capture flow.
- Includes stop/start flags, transcript field, and final/error markers.

## 7) Frontend Architecture (frontend)

### frontend/package.json
- React 18 + Vite 5 setup.
- Scripts:
  - npm run dev
  - npm run build
  - npm run preview

### frontend/src/main.jsx
- React app bootstrap and mount point.

### frontend/src/App.jsx
- Main web client UI and behavior.
- Includes:
  - Sidebar/navigation sections.
  - Chat message timeline.
  - Structured rendering for install/media options.
  - Terminal execution output parser/display block.
  - Personality and state controls.
  - Local storage persistence for chat history.
- API target points to local backend at 127.0.0.1:8000.

### frontend/dist
- Build output artifacts (generated).

## 8) Data Layer And Schema

### sql/001_context_schema.sql
- Versioned SQLite schema for local context persistence.
- Exists to keep DB model trackable in source control.

### data/nexus_context.db
- Runtime SQLite database file.
- Stores conversation turns and preferences.
- Important hygiene note:
  - Should not include private local data when preparing clean commits for remote repositories.

### data/.gitkeep
- Keeps the data directory present in git when runtime DB is excluded.

## 9) Runtime Modes (How To Run)

From repository root:

1) API mode
- python api_server.py

2) Terminal mode
- python main.py

3) GUI mode
- python jarvis_gui.py

4) Frontend dev mode
- cd frontend
- npm install
- npm run dev -- --host 127.0.0.1 --port 8080

5) One-click launcher
- start_nexusai.bat

## 10) End-To-End Command Processing Flow

Input flow:
1. User submits command via terminal, GUI, or frontend API call.
2. CommandProcessor receives and normalizes input.
3. Pending state checks run first:
   - confirmation
   - install follow-up
   - macro follow-up
   - write-session follow-up
   - play-selection follow-up
4. AI intent plan generated if AI is available.
5. Intent plan is applied only when valid and confidence >= threshold.
6. If no plan accepted, legacy interpretation/routing path executes.
7. System action returns response.
8. Response persisted in history/context and returned to caller.

Safety-critical behavior:
- High-risk operations can be converted into explicit confirm/cancel flows.
- Macro and install paths use additional step gating and explicit user intent.

## 11) AI, Intent, And Context Model

AI usage modes:
- Intent parsing and plan generation.
- Command normalization assistance.
- Writing/generative content support.

IntentPlan model purpose:
- Make AI routing deterministic and inspectable.
- Reduce free-form interpretation errors.
- Enable confidence-based execution boundaries.

Context persistence strategy:
- Keep local-first conversational memory in SQLite.
- Provide export/import commands for backups/migration.
- Keep schema versioned in sql/ for future reproducibility.

## 12) Security And Safety Model

Existing protections:
- Prompt injection and suspicious input checks in ai_security.py.
- Command allowlists and system action restrictions.
- Confirmation prompts for risky commands.
- Protected process safeguards in kill/close operations.

Known security debt to track:
- API authentication is not enabled for localhost endpoints.
- CORS and trust boundaries should be reviewed for production hardening.
- Install/package execution paths require strict input validation over time.

## 13) Testing, Verification, And Quality Gates

Current checks used in active development:
- python verify_features.py
  - Current integration-style regression suite (latest run: 21/21 pass, 0 failed).
- python -m compileall ...
  - Syntax-level validation for Python code.
- npm run build (frontend)
  - Frontend compilation validation.

Latest verify_features.py detailed results (all currently covered features):
1. Clipboard Read: PASS
2. Clipboard Summary: PASS
3. Timer: PASS
4. Screenshot: PASS
5. Battery Status: PASS
6. RAM Usage: PASS
7. Disk Space: PASS
8. IP Address: PASS
9. WiFi Name: PASS
10. Window Snap Left: PASS
11. Enable TTS: PASS
12. Disable TTS: PASS
13. File Search: PASS
14. Weather: PASS
15. Save Macro: PASS
16. List Macros: PASS
17. Delete Macro: PASS
18. History Check: PASS
19. Context Repeat Setup (Date): PASS
20. Context Repeat: PASS
21. Reminder: PASS

Summary:
- Total tests: 21
- Passed: 21
- Failed: 0

Observed testing gap:
- pytest suite not currently populated/discovered.
- Recommendation:
  - Add unit tests for command_processor and ai_processor parsing logic.
  - Add integration tests for api_server endpoints.
  - Add isolated tests for context_store import/export merge semantics.

## 14) Known Limitations And Technical Debt

Main limitations:
- Large monolithic modules:
  - command_processor.py
  - system_actions.py
- TTS/audio pathways are partially degraded/disabled in common usage.
- Multi-user profile separation is not implemented.
- Regex-heavy routing still coexists with AI planner path.

Refactor priorities:
1. Split command_processor.py into intent, safety, and workflow submodules.
2. Split system_actions.py by domain (media, apps, macros, install, system utilities).
3. Formalize typed response contracts between backend and frontend.
4. Add automated tests and CI validation matrix.

## 15) Recent Implementation History (Most Relevant)

Completed in recent work:
- Added local context store module with SQLite persistence.
- Added IntentPlan structure and AI-first planning path.
- Integrated context store loading/saving in command processor.
- Added context export/import commands and API endpoints.
- Updated README with memory architecture and endpoints.
- Re-ran regression verification successfully.

Audit outcomes from recent project-wide verification:
- Frontend build succeeded.
- Python compile checks succeeded.
- verify_features.py passed fully.
- No significant runtime syntax blockers found.
- Primary follow-up items are test expansion and runtime DB hygiene.

## 16) New Agent Working Playbook

When starting a new task in this repo:
1. Identify target mode impacted (API, command engine, GUI, frontend).
2. Trace through command_processor.py first for behavior changes.
3. If adding AI behavior, update ai_processor.py and intent_planner.py together.
4. If action side effects are needed, extend system_actions.py with safe gating.
5. If persistence changes are needed, modify context_store.py and schema SQL.
6. Validate with:
   - python verify_features.py
   - frontend build
   - compile checks
7. Capture limitations and migration notes in README and this file if architecture changes.

## 17) Suggested Immediate Next Actions

1. Decide and enforce policy for tracking or ignoring data/nexus_context.db before remote commits.
2. Add a real pytest test suite and baseline coverage threshold.
3. Create module split roadmap for command_processor.py and system_actions.py.
4. Add API auth toggle for non-local environments.
5. Add docs for endpoint request/response examples and failure models.

## 18) File Ownership Cheat Sheet

Backend runtime and API:
- api_server.py
- src/jarvis/core.py
- src/jarvis/command_processor.py
- src/jarvis/system_actions.py

AI and safety:
- src/jarvis/ai_processor.py
- src/jarvis/intent_planner.py
- src/jarvis/ai_security.py

Persistence:
- src/jarvis/context_store.py
- sql/001_context_schema.sql
- data/nexus_context.db

Frontend:
- frontend/src/App.jsx
- frontend/src/main.jsx
- frontend/package.json

Validation and ops:
- verify_features.py
- start_nexusai.bat
- requirements.txt
- README.md

---

Last updated: 2026-03-21
Prepared for: full project handoff to a new coding agent
Scope: architecture, behavior, operations, risks, and continuity context
