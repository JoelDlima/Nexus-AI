"""
NEXUS AI Command Processor Module
=================================

Central command processing and routing system.
"""

import re
import time
import difflib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .system_actions import SystemActions
from .ai_processor import AIProcessor
from .context_store import LocalContextStore
from .intent_planner import IntentPlan


class CommandProcessor:
    """Processes and routes user commands to appropriate handlers."""
    
    def __init__(self, ai_processor: Optional[AIProcessor] = None, safe_mode: bool = True):
        self.system_actions = SystemActions()
        self.ai_processor = ai_processor
        self.safe_mode = safe_mode
        self.intent_confidence_threshold = 0.62
        self.jokes = [
            "Why do programmers prefer dark mode? Because light attracts bugs!",
            "Why did the programmer quit his job? He didn't get arrays!",
            "How many programmers does it take to change a light bulb? None, that's a hardware problem!",
            "Why do Python programmers prefer snake_case? Because they can't C the point of camelCase!",
        ]
        self.joke_index = 0
        
        # Feature 5: Command History
        self.command_history = []  # List of (command, response) tuples
        self.max_history = 20
        
        # Feature 9: Conversational Memory
        self.conversation_memory = []  # Last N exchanges for AI context
        self.max_memory = 24
        self.max_context_turns = 10
        self.context_store = LocalContextStore()
        
        # Feature 12: TTS toggle
        self.tts_enabled = False

        # Agentic execution safety state
        self.pending_confirmation: Optional[Dict[str, object]] = None
        self.pending_install_plan: Optional[Dict[str, object]] = None
        self.pending_macro_run: Optional[Dict[str, object]] = None
        self.pending_write_session: Optional[Dict[str, object]] = None
        self.pending_play_selection: Optional[Dict[str, object]] = None
        self._load_persistent_context()
    
    def process_command(self, command: str, use_ai: bool = True) -> str:
        """
        Process a user command and return an appropriate response.
        
        Args:
            command: Raw command text from user
            use_ai: Whether to use AI interpretation
            
        Returns:
            Response string
        """
        if not command or not command.strip():
            return "I didn't catch that. Could you please repeat?"
        
        original_command = command
        processed_command = command.lower().strip()

        # Confirmation and cancellation flow for risky actions
        confirmation_response = self._handle_confirmation_command(processed_command)
        if confirmation_response:
            return confirmation_response

        # Multi-turn clarification flow for generated writing.
        write_followup_response = self._handle_write_followup(original_command)
        if write_followup_response:
            self._save_to_history(original_command, write_followup_response)
            return write_followup_response

        # Multi-turn play selection flow: offer top 3 YouTube results and let user pick one.
        play_followup_response = self._handle_play_followup(original_command)
        if play_followup_response:
            self._save_to_history(original_command, play_followup_response)
            return play_followup_response

        # Agentic install flow: install X -> options -> choose -> confirm -> execute
        install_response = self._handle_install_flow(processed_command)
        if install_response:
            self._save_to_history(original_command, install_response)
            return install_response

        # Capability/identity questions should bypass command interpretation.
        capability_response = self._handle_capability_or_identity_query(original_command)
        if capability_response:
            self._save_to_history(original_command, capability_response)
            return capability_response
        
        # Feature 5: Handle "repeat" / "do that again" / "last command"
        if processed_command in ['repeat', 'do that again', 'again', 'redo', 'repeat that', 'run that again']:
            if self.command_history:
                last_cmd, last_resp = self.command_history[-1]
                return self.process_command(last_cmd)
            return "No previous command to repeat."
        
        if processed_command in ['last command', 'what was my last command', 'history']:
            if self.command_history:
                lines = ["📜 Recent commands:"]
                for cmd, resp in self.command_history[-5:]:
                    lines.append(f"  → \"{cmd}\" → {resp[:60]}...")
                return "\n".join(lines)
            return "No command history yet."
        
        # Feature 12: TTS toggle
        if processed_command in ['enable tts', 'turn on tts', 'enable speech', 'turn on speech', 'enable voice', 'speak responses']:
            self.tts_enabled = True
            return "🔊 Text-to-speech enabled. I'll speak my responses."
        
        if processed_command in ['disable tts', 'turn off tts', 'disable speech', 'turn off speech', 'disable voice', 'mute responses', 'stop speaking']:
            self.tts_enabled = False
            return "🔇 Text-to-speech disabled."
        
        # Check for compound commands FIRST (before AI can mangle them)
        compound_result = self._handle_compound_command(original_command)
        if compound_result:
            self._save_to_history(original_command, compound_result)
            return compound_result

        # AI-first structured intent planning with confidence gating.
        intent_plan = None
        if use_ai and self.ai_processor and self.ai_processor.is_available:
            intent_plan = self._build_intent_plan(original_command)
            planned_response = self._apply_intent_plan(intent_plan)
            if planned_response is not None:
                self._save_to_history(original_command, planned_response)
                return planned_response
        
        # Try AI interpretation first if available
        if use_ai and self.ai_processor and self.ai_processor.is_available and self._is_command_like_input(original_command):
            apps_info = self.system_actions.get_available_apps()
            context = self._build_interpretation_context()
            interpreted = self.ai_processor.interpret_command(
                original_command,
                apps_info['openable'],
                apps_info['closeable'],
                context=context,
            )
            if interpreted:
                processed_command = interpreted
        
        # Route to appropriate handler
        if self._requires_confirmation(processed_command):
            self.pending_confirmation = {
                "type": "command",
                "command": processed_command,
                "original_command": original_command,
            }
            return self._format_confirmation_prompt(
                processed_command,
                "This looks like a high-risk action."
            )

        response = self._route_command(processed_command)
        
        # Save to history and memory
        self._save_to_history(original_command, response)
        
        # Feature 12: Speak response if TTS enabled
        if self.tts_enabled:
            self.system_actions.speak_text(response)
        
        return response

    def _load_persistent_context(self) -> None:
        """Load recent conversation turns from local SQLite store."""
        try:
            turns = self.context_store.load_recent_turns(limit=self.max_memory)
        except Exception:
            turns = []

        if turns:
            self.conversation_memory = turns[-self.max_memory :]

    def _build_intent_plan(self, original_command: str) -> Optional[IntentPlan]:
        """Ask AI for structured plan before regex routing."""
        if not self.ai_processor or not self.ai_processor.is_available:
            return None

        apps_info = self.system_actions.get_available_apps()
        context = self._build_interpretation_context()
        try:
            return self.ai_processor.create_intent_plan(
                original_command,
                apps_info.get("openable", []),
                apps_info.get("closeable", []),
                context=context,
            )
        except Exception:
            return None

    def _apply_intent_plan(self, plan: Optional[IntentPlan]) -> Optional[str]:
        """Apply high-confidence AI plan and return response when used."""
        if not plan or not plan.is_valid:
            return None
        if plan.confidence < self.intent_confidence_threshold:
            return None

        if plan.intent_type == "write_request" and plan.payload:
            target_app = (plan.target_app or "notepad").strip()
            return self._start_write_session(target_app, plan.payload)

        if plan.intent_type == "play_media" and plan.payload:
            platform = (plan.platform or "youtube").strip().lower()
            if platform not in {"youtube", "spotify"}:
                platform = "youtube"
            return self._handle_play_command(plan.payload, platform)

        if plan.intent_type == "system_command" and plan.normalized_command:
            if self._requires_confirmation(plan.normalized_command):
                self.pending_confirmation = {
                    "type": "command",
                    "command": plan.normalized_command,
                    "original_command": plan.normalized_command,
                }
                reason = plan.user_facing_reason or "This looks like a high-risk action."
                return self._format_confirmation_prompt(plan.normalized_command, reason)
            return self._route_command(plan.normalized_command)

        if plan.intent_type == "chat":
            return None

        return None

    def _handle_confirmation_command(self, command: str) -> Optional[str]:
        """Handle explicit confirm/cancel commands for pending risky actions."""
        cancel_match = re.search(
            r'^(?:cancel|abort|never\s*mind|stop|skip|forget\s*(?:it|this)|no\s*thanks)'
            r'(?:\s+(?:this|that|the)\s*(?:request|action|flow|task)?)?[.!]?$',
            command,
            re.IGNORECASE,
        )
        if cancel_match:
            if self.pending_confirmation or self.pending_install_plan or self.pending_macro_run or self.pending_write_session or self.pending_play_selection:
                self.pending_confirmation = None
                self.pending_install_plan = None
                self.pending_macro_run = None
                self.pending_write_session = None
                self.pending_play_selection = None
                return "Cancelled the pending action."
            return "No pending action to cancel."

        confirm_match = re.search(
            r'^(?:confirm|yes|yep|yeah|ok|okay|proceed|approve|go\s*ahead|continue|do\s*it|sounds\s*good)'
            r'(?:\s+please)?[.!]?$',
            command,
            re.IGNORECASE,
        )
        if confirm_match:
            if not self.pending_confirmation:
                return "No pending action to confirm."

            pending = self.pending_confirmation
            self.pending_confirmation = None

            if pending.get("type") == "command":
                risky_command = pending.get("command", "")
                if not risky_command:
                    return "Pending command is invalid."
                return self._route_command(risky_command)

            if pending.get("type") == "install":
                option_index = int(pending.get("option_index", "-1"))
                package_name = pending.get("package_name", "")
                options = pending.get("options", [])
                if option_index < 0 or option_index >= len(options):
                    return "Selected install option is no longer valid. Please run the install request again."

                selected = options[option_index]
                self.pending_install_plan = None
                return self._execute_install_selection(selected, str(package_name), run_as_admin=False)

            if pending.get("type") == "macro_step":
                if not self.pending_macro_run:
                    return "No pending macro step to confirm."
                return self._continue_macro_execution(confirmed_risky_step=True)

        return None

    def _handle_play_followup(self, command: str) -> Optional[str]:
        """Handle follow-up selection for pending YouTube playback choices."""
        if not self.pending_play_selection:
            return None

        created_at = float(self.pending_play_selection.get("created_at", 0.0) or 0.0)
        if created_at and (time.time() - created_at) > 120:
            self.pending_play_selection = None
            return "Play selection timed out. Say 'play <song or video>' again."

        cleaned = command.strip().lower()
        choice_map = {
            "1": 1,
            "2": 2,
            "3": 3,
            "option 1": 1,
            "option 2": 2,
            "option 3": 3,
            "first": 1,
            "second": 2,
            "third": 3,
            "play first": 1,
            "play second": 2,
            "play third": 3,
        }

        selected_number = choice_map.get(cleaned)
        if selected_number is None:
            number_match = re.fullmatch(r'(?:option\s+)?([1-3])', cleaned)
            if number_match:
                selected_number = int(number_match.group(1))

        if selected_number is None:
            # Keep the selection context alive, but only intercept clearly related follow-ups.
            if re.fullmatch(r'(?:choose|pick|play)\s+.*', cleaned):
                return "Reply with 1, 2, or 3 to play one of the suggested YouTube results, or say cancel."
            return None

        results = self.pending_play_selection.get("results", [])
        if not isinstance(results, list) or not results:
            self.pending_play_selection = None
            return "Play options are no longer available. Say 'play <song or video>' again."

        selected_index = selected_number - 1
        if selected_index < 0 or selected_index >= len(results):
            return f"Please choose a number between 1 and {len(results)}."

        selected = results[selected_index]
        video_id = str(selected.get("video_id", "")).strip()
        title = str(selected.get("title", "Selected video")).strip() or "Selected video"
        channel = str(selected.get("channel", "")).strip()

        self.pending_play_selection = None
        if not video_id:
            return "That result is missing a playable video link. Try another choice."

        if self.system_actions.play_youtube_video_in_brave(video_id):
            if channel:
                return f"Playing '{title}' by {channel} on YouTube in Brave."
            return f"Playing '{title}' on YouTube in Brave."
        return "I couldn't open Brave to play that video. Make sure Brave is installed and try again."

    def _handle_install_flow(self, command: str) -> Optional[str]:
        """Plan install options and require explicit confirmation before execution."""
        install_match = re.match(
            r'^(?:install|setup|add)\s+([a-zA-Z0-9._+-][a-zA-Z0-9._+\-\s]{1,80})$',
            command,
            re.IGNORECASE,
        )

        if install_match:
            package_name = self._extract_install_target(install_match.group(1))
            if not package_name:
                return "Please specify what to install, for example: install powerpoint"
            options = self.system_actions.find_install_options(package_name)
            if not options:
                return (
                    f"I could not find install options for '{package_name}'. "
                    "Try a more specific package name."
                )

            self.pending_install_plan = {
                "package_name": package_name,
                "options": options,
                "created_at": time.time(),
            }
            return self._format_install_options(package_name, options)

        option_match = re.match(
            r'^(?:install\s+)?(?:option\s+)?(\d+)$',
            command,
            re.IGNORECASE,
        )
        if option_match and self.pending_install_plan:
            option_number = int(option_match.group(1))
            options = self.pending_install_plan.get("options", [])
            package_name = str(self.pending_install_plan.get("package_name", ""))

            if option_number < 1 or option_number > len(options):
                return f"Option must be between 1 and {len(options)}."

            selected_index = option_number - 1
            selected = options[selected_index]
            self.pending_confirmation = {
                "type": "install",
                "package_name": package_name,
                "option_index": str(selected_index),
                "options": options,
            }
            return self._format_confirmation_prompt(
                selected.get("preview", "Install action"),
                f"Selected install option {option_number} for '{package_name}'."
            )

        confirm_option_match = re.match(
            r'^confirm\s+install\s+(\d+)$',
            command,
            re.IGNORECASE,
        )
        if confirm_option_match and self.pending_install_plan:
            option_number = int(confirm_option_match.group(1))
            options = self.pending_install_plan.get("options", [])
            package_name = str(self.pending_install_plan.get("package_name", ""))

            if option_number < 1 or option_number > len(options):
                return f"Option must be between 1 and {len(options)}."

            selected = options[option_number - 1]
            self.pending_install_plan = None
            self.pending_confirmation = None
            return self._execute_install_selection(selected, package_name, run_as_admin=False)

        confirm_option_admin_match = re.match(
            r'^confirm\s+install\s+(\d+)\s+(?:as\s+admin|admin)$',
            command,
            re.IGNORECASE,
        )
        if confirm_option_admin_match and self.pending_install_plan:
            option_number = int(confirm_option_admin_match.group(1))
            options = self.pending_install_plan.get("options", [])
            package_name = str(self.pending_install_plan.get("package_name", ""))

            if option_number < 1 or option_number > len(options):
                return f"Option must be between 1 and {len(options)}."

            selected = options[option_number - 1]
            self.pending_install_plan = None
            self.pending_confirmation = None
            return self._execute_install_selection(selected, package_name, run_as_admin=True)

        return None

    def _requires_confirmation(self, command: str) -> bool:
        """Classify high-risk actions that need explicit user confirmation."""
        if not self.safe_mode:
            return False

        # Macro housekeeping is local app state, not destructive system deletion.
        if re.search(r'^\s*(?:delete|remove)\s+macro\b', command, re.IGNORECASE):
            return False

        risky_patterns = [
            r'\buninstall\b',
            r'\bremove\b.+\b(app|application|program|file|folder)\b',
            r'\bdelete\b',
            r'\bformat\b',
            r'\bshutdown\b',
            r'\brestart\b',
            r'\btaskkill\b',
        ]
        return any(re.search(pattern, command, re.IGNORECASE) for pattern in risky_patterns)

    def set_safe_mode(self, enabled: bool) -> None:
        """Enable or disable confirmation gating for risky actions."""
        self.safe_mode = bool(enabled)

    def _format_confirmation_prompt(self, action_preview: str, reason: str) -> str:
        """Create a consistent confirmation prompt for risky operations."""
        return (
            f"Plan preview: {action_preview}\n"
            f"Reason: {reason}\n"
            "Reply with 'confirm' to proceed or 'cancel' to abort."
        )

    def _format_install_options(self, package_name: str, options: list) -> str:
        """Render install choices in a compact readable format."""
        lines = [
            f"I found install options for '{package_name}':",
            "",
        ]
        for index, option in enumerate(options, start=1):
            source = option.get("source", "unknown")
            trust = option.get("trust", "unknown")
            preview = option.get("preview", "No preview available")
            note = option.get("note", "")
            lines.append(f"{index}. [{source} | trust: {trust}] {preview}")
            if note:
                lines.append(f"   -> {note}")

        lines.append("")
        lines.append("Choose with 'option <number>' then 'confirm', or run 'confirm install <number>'.")
        lines.append("If elevation is needed, run 'confirm install <number> as admin'.")
        lines.append("Say 'cancel' to abort.")
        return "\n".join(lines)

    def _execute_install_selection(self, selected: Dict[str, object], package_name: str, run_as_admin: bool) -> str:
        """Execute selected install option and append verification output."""
        success, message = self.system_actions.execute_install_option(selected, run_as_admin=run_as_admin)
        verification = self.system_actions.verify_install(package_name)
        status = "SUCCESS" if success else "FAILED"
        mode_text = " (admin mode)" if run_as_admin else ""
        return f"Install {status}{mode_text}: {message}\n{verification}"

    def _extract_install_target(self, raw_target: str) -> str:
        """Normalize natural-language install targets to package keywords."""
        target = raw_target.strip().lower()

        filler_patterns = [
            r'\s+for\s+me.*$',
            r'\s+using\s+(?:powershell|cmd|command\s*prompt|terminal).*$' ,
            r'\s+via\s+(?:powershell|cmd|terminal).*$' ,
            r'\s+in\s+(?:powershell|cmd|terminal).*$' ,
            r'\s+please$' ,
            r'\s+now$' ,
        ]
        for pattern in filler_patterns:
            target = re.sub(pattern, '', target, flags=re.IGNORECASE).strip()

        alias_map = {
            'ms powerpoint': 'powerpoint',
            'microsoft powerpoint': 'powerpoint',
            'ms word': 'word',
            'microsoft word': 'word',
            'ms excel': 'excel',
            'microsoft excel': 'excel',
        }
        return alias_map.get(target, target)

    def _start_macro_execution(self, name: str, commands: List[str]) -> str:
        """Initialize macro execution state and start safe replay."""
        self.pending_macro_run = {
            "name": name,
            "commands": commands,
            "index": 0,
            "trace": [],
            "started_at": time.time(),
        }
        return self._continue_macro_execution(confirmed_risky_step=False)

    def _continue_macro_execution(self, confirmed_risky_step: bool) -> str:
        """Continue macro until next risky checkpoint or completion."""
        if not self.pending_macro_run:
            return "No active macro run."

        commands = self.pending_macro_run["commands"]
        index = int(self.pending_macro_run["index"])

        while index < len(commands):
            step_command = str(commands[index]).strip().lower()
            if not step_command:
                self.pending_macro_run["trace"].append(f"{index + 1}. skipped (empty command)")
                index += 1
                self.pending_macro_run["index"] = index
                continue

            requires_confirm = self._requires_confirmation(step_command)
            if requires_confirm and not confirmed_risky_step:
                self.pending_confirmation = {
                    "type": "macro_step",
                    "step_index": index,
                    "command": step_command,
                }
                self.pending_macro_run["index"] = index
                return self._format_confirmation_prompt(
                    f"Macro step {index + 1}: {step_command}",
                    "This macro step is high-risk."
                )

            step_result = self._route_command(step_command)
            self.pending_macro_run["trace"].append(f"{index + 1}. {step_command} -> {step_result}")
            index += 1
            self.pending_macro_run["index"] = index
            confirmed_risky_step = False
            time.sleep(0.3)

        macro_name = str(self.pending_macro_run.get("name", "macro"))
        trace_lines = self.pending_macro_run.get("trace", [])
        self.pending_macro_run = None
        self.pending_confirmation = None
        return f"Macro '{macro_name}' completed.\nExecution trace:\n" + "\n".join(trace_lines)
    
    def _save_to_history(self, command: str, response: str):
        """Save command to history and conversational memory."""
        self.command_history.append((command, response))
        if len(self.command_history) > self.max_history:
            self.command_history.pop(0)

        interaction_mode = "command" if self._is_command_like_input(command) else "chat"
        self.conversation_memory.append({
            "user": command,
            "assistant": response,
            "mode": interaction_mode,
            "timestamp": time.time(),
        })
        if len(self.conversation_memory) > self.max_memory:
            self.conversation_memory.pop(0)

        try:
            self.context_store.save_turn(command, response, interaction_mode)
        except Exception:
            pass

    def _build_interpretation_context(self) -> str:
        """Create compact context from recent turns for command interpretation."""
        if not self.conversation_memory:
            return ""

        selected = self.conversation_memory[-self.max_context_turns:]
        lines = []
        for turn in selected:
            mode = turn.get("mode", "chat")
            user = str(turn.get("user", "")).strip()
            assistant = str(turn.get("assistant", "")).strip()
            if not user and not assistant:
                continue
            lines.append(f"[{mode}] User: {user}")
            lines.append(f"[{mode}] Assistant: {assistant}")
        return "\n".join(lines)

    def _handle_write_followup(self, user_input: str) -> Optional[str]:
        """Collect adaptive clarifications for pending generated writing sessions."""
        if not self.pending_write_session:
            return None

        session = self.pending_write_session
        answers = dict(session.get("answers", {}))
        raw_value = user_input.strip()

        if not raw_value:
            return self._next_write_question()

        lowered = raw_value.lower()
        active_questions = self._get_active_write_questions(session)

        if any(phrase in lowered for phrase in ["your choice", "you decide", "up to you", "whatever you think", "any way you like", "you pick"]):
            for question in active_questions:
                answers.setdefault(question["key"], "assistant's choice")
        else:
            extracted = self._extract_write_preferences(raw_value)
            if extracted:
                answers.update(extracted)

            remaining = self._get_active_write_questions({**session, "answers": answers})
            if remaining:
                current_key = remaining[0]["key"]
                if current_key not in answers:
                    answers[current_key] = "not specified" if lowered in {"skip", "no preference", "any", "your call"} else raw_value

        session["answers"] = answers

        if self._get_active_write_questions(session):
            return self._next_write_question()

        return self._finalize_write_session(session)

    def _next_write_question(self) -> str:
        """Return the next clarification question for pending write sessions."""
        if not self.pending_write_session:
            return "No pending writing request."

        session = self.pending_write_session
        questions = self._get_active_write_questions(session)
        intro_shown = bool(session.get("intro_shown", False))

        if not questions:
            return "Thanks. Generating your draft now..."

        prompt = str(questions[0].get("prompt", "Could you share one more detail?"))
        if not intro_shown:
            session["intro_shown"] = True
            request_text = str(session.get("request_text", ""))
            return (
                f"Understood. I will draft: '{request_text}'.\n"
                f"One quick question before I generate: {prompt}"
            )
        return f"Quick follow-up: {prompt}"

    def _start_write_session(self, app_name: str, request_text: str) -> str:
        """Initialize clarification state for generated writing requests."""
        inferred_answers = self._infer_write_defaults(request_text)
        inferred_answers.update(self._extract_write_preferences(request_text))
        content_type = self._detect_write_content_type(request_text)
        clarification_questions = self._select_write_clarification_questions(
            request_text,
            inferred_answers,
            content_type,
        )

        self.pending_write_session = {
            "app_name": app_name,
            "request_text": request_text,
            "answers": inferred_answers,
            "intro_shown": False,
            "content_type": content_type,
            "questions": clarification_questions,
            "created_at": time.time(),
        }

        if not clarification_questions:
            return self._finalize_write_session(self.pending_write_session)

        return self._next_write_question()

    def _get_active_write_questions(self, session: Dict[str, object]) -> List[Dict[str, str]]:
        """Return unresolved clarification prompts for the current write session."""
        questions = session.get("questions", [])
        answers = session.get("answers", {})
        return [q for q in questions if q.get("key") not in answers]

    def _select_write_clarification_questions(
        self,
        request_text: str,
        answers: Dict[str, str],
        content_type: str,
    ) -> List[Dict[str, str]]:
        """Pick at most one high-value clarification question based on missing intent."""
        if content_type in {"code", "recipe"}:
            return []

        lowered = request_text.lower()
        candidates: List[Dict[str, str]] = []

        if content_type in {"email", "letter", "message", "proposal"} and "audience" not in answers:
            candidates.append({"key": "audience", "prompt": "Who is this for?"})

        if "tone" not in answers and not any(word in lowered for word in ["formal", "casual", "friendly", "professional", "funny", "serious"]):
            candidates.append({"key": "tone", "prompt": "What tone should I use (for example, formal, friendly, concise)?"})

        if "constraints" not in answers and len(lowered.split()) < 10:
            candidates.append({"key": "constraints", "prompt": "Any must-include point or specific outcome to mention?"})

        if "length" not in answers and content_type in {"email", "post", "summary", "note"} and "constraints" in answers:
            candidates.append({"key": "length", "prompt": "Preferred length (for example, short, one paragraph, or detailed)?"})

        return candidates[:1]

    def _extract_write_preferences(self, text: str) -> Dict[str, str]:
        """Parse structured writing hints from free-form language."""
        parsed: Dict[str, str] = {}
        lowered = text.lower()

        patterns = {
            "audience": r'(?:audience|for)\s*[:=-]\s*([^,;]+)',
            "tone": r'(?:tone|style)\s*[:=-]\s*([^,;]+)',
            "length": r'(?:length|size|words?)\s*[:=-]\s*([^,;]+)',
            "constraints": r'(?:constraints?|key\s*points?|must\s*include)\s*[:=-]\s*([^,;]+)',
        }
        for key, pattern in patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                parsed[key] = match.group(1).strip()

        audience_match = re.search(r'\b(?:email|letter|message)?\s*(?:to|for)\s+([a-z0-9][^,.;]{1,50})', lowered, re.IGNORECASE)
        if audience_match and "audience" not in parsed:
            parsed["audience"] = audience_match.group(1).strip()

        tone_keywords = {
            "formal": "formal and professional",
            "professional": "formal and professional",
            "casual": "casual and friendly",
            "friendly": "friendly and warm",
            "concise": "concise and direct",
            "persuasive": "persuasive",
            "funny": "light and playful",
            "serious": "serious and respectful",
        }
        if "tone" not in parsed:
            for keyword, mapped in tone_keywords.items():
                if re.search(rf'\b{re.escape(keyword)}\b', lowered):
                    parsed["tone"] = mapped
                    break

        if "length" not in parsed:
            if re.search(r'\b(very\s+short|short|brief|quick|concise)\b', lowered):
                parsed["length"] = "short"
            elif re.search(r'\b(detailed|long|in\s+depth|comprehensive)\b', lowered):
                parsed["length"] = "detailed"
            elif re.search(r'\bone\s+paragraph\b', lowered):
                parsed["length"] = "one paragraph"

        constraint_match = re.search(r'\b(?:include|mention|cover|focus\s+on|must\s+include)\s+(.+)', text, re.IGNORECASE)
        if constraint_match and "constraints" not in parsed:
            parsed["constraints"] = constraint_match.group(1).strip()

        if re.search(r'\b(bullet\s*points?|bullets?|list\b|step\s*by\s*step|sections?)\b', lowered):
            parsed["format"] = "structured"

        return parsed

    def _infer_write_defaults(self, request_text: str) -> Dict[str, str]:
        """Infer defaults from the request to minimize follow-up questions."""
        inferred: Dict[str, str] = {}
        lowered = request_text.lower()

        content_type = self._detect_write_content_type(request_text)
        if content_type != "general":
            inferred["content_type"] = content_type

        audience_match = re.search(r'\b(?:email|letter|message)?\s*(?:to|for)\s+([a-z0-9][^,.;]{1,50})', request_text, re.IGNORECASE)
        if audience_match:
            inferred["audience"] = audience_match.group(1).strip()

        if "boss" in lowered or "manager" in lowered or "hr" in lowered:
            inferred["audience"] = "manager or workplace audience"

        if "formal" in lowered:
            inferred["tone"] = "formal and professional"
        elif "casual" in lowered:
            inferred["tone"] = "casual and friendly"

        if "email" in lowered:
            inferred["length"] = "short email length"
        elif "letter" in lowered:
            inferred["length"] = "one concise letter"
        elif "summary" in lowered:
            inferred["length"] = "short summary"

        if any(word in lowered for word in ["bullet", "list", "step-by-step", "sections"]):
            inferred["format"] = "structured"

        return inferred

    def _detect_write_content_type(self, text: str) -> str:
        """Detect requested writing type for better structure and defaults."""
        lowered = text.lower()
        if any(token in lowered for token in ["leetcode", "code", "algorithm", "class solution", "c++", "python", "javascript", "java ", "compile"]):
            return "code"
        if "recipe" in lowered:
            return "recipe"
        if "email" in lowered:
            return "email"
        if "letter" in lowered:
            return "letter"
        if "proposal" in lowered:
            return "proposal"
        if "summary" in lowered:
            return "summary"
        if "post" in lowered or "blog" in lowered:
            return "post"
        if "message" in lowered or "text" in lowered:
            return "message"
        if "note" in lowered:
            return "note"
        return "general"

    def _finalize_write_session(self, session: Dict[str, Any]) -> str:
        """Generate, open app, and type composed content; then clear pending session."""
        self.pending_write_session = None
        app_name = str(session.get("app_name", "notepad"))
        generated_text = self._generate_write_content(session)

        success, msg = self.system_actions.find_and_open_app(app_name)
        if not success:
            return f"I drafted the text but could not open {app_name}: {msg}\n\nDraft:\n{generated_text}"

        if self.system_actions.type_text(generated_text):
            chars = len(generated_text)
            preview = generated_text[:120].replace("\n", " ")
            return (
                f"Generated and typed content in {app_name}.\n"
                f"Summary: {chars} characters typed.\n"
                f"Preview: {preview}{'...' if chars > 120 else ''}"
            )

        return f"Opened {app_name} and generated content, but typing failed.\n\nDraft:\n{generated_text}"

    def _classify_typing_payload(self, payload: str, full_command: str) -> Tuple[str, str]:
        """Classify typing payload as literal text or generated-writing request."""
        text = payload.strip()
        if not text:
            return ("literal", text)

        if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
            return ("literal", text[1:-1])

        writing_keywords = [
            "write", "draft", "compose", "letter", "recipe", "email", "note", "message",
            "blog", "summary", "proposal", "announcement", "bio", "description", "post",
            "code", "leetcode", "function", "class", "algorithm", "c++", "python", "javascript",
        ]
        lower_text = text.lower()
        lower_command = full_command.lower()
        if any(keyword in lower_text for keyword in writing_keywords):
            return ("generative", text)
        if any(keyword in lower_command for keyword in writing_keywords):
            return ("generative", text)

        # Multi-word topical requests are usually better treated as drafted content.
        if len(lower_text.split()) >= 4:
            topical_hints = ["about", "for", "to", "on", "regarding"]
            if any(f" {hint} " in f" {lower_text} " for hint in topical_hints):
                return ("generative", text)

        return ("literal", text)

    def _generate_write_content(self, session: Dict[str, object]) -> str:
        """Generate final writing content with structure-aware instructions and fallback."""
        topic = str(session.get("request_text", ""))
        answers = session.get("answers", {})
        audience = str(answers.get("audience", "general audience"))
        tone = str(answers.get("tone", "clear and friendly"))
        length = str(answers.get("length", "short"))
        constraints = str(answers.get("constraints", "none"))
        content_type = str(answers.get("content_type", session.get("content_type", "general")))
        format_pref = str(answers.get("format", ""))

        structure_hint = self._build_structure_hint(content_type, format_pref)
        writing_goal = "Write final text that is ready to paste and send."
        if content_type == "code":
            writing_goal = "Write complete, correct, compilable code only."

        prompt = (
            f"{writing_goal} "
            "Return only the final draft text with clear structure. Do not include explanations.\n"
            f"Task: {topic}\n"
            f"Content type: {content_type}\n"
            f"Audience: {audience}\n"
            f"Tone: {tone}\n"
            f"Length: {length}\n"
            f"Constraints: {constraints}\n"
            f"Formatting: {structure_hint}"
        )

        if self.ai_processor and self.ai_processor.is_available:
            context = (
                "You generate polished, actionable drafts for a desktop typing assistant. "
                "Prefer headings, bullet points, and short paragraphs over one long block when helpful."
            )
            if content_type == "code":
                context = (
                    "You generate production-quality code snippets for direct typing into an editor. "
                    "Output only code, no commentary, and no duplicate blocks."
                )
            generated = self.ai_processor.generate_response(prompt, context=context)
            if generated and isinstance(generated, str) and generated.strip():
                return generated.strip()

        return self._build_fallback_write_content(
            topic=topic,
            content_type=content_type,
            audience=audience,
            tone=tone,
            length=length,
            constraints=constraints,
        )

    def _build_structure_hint(self, content_type: str, format_pref: str) -> str:
        """Return formatting guidance string for model generation."""
        if format_pref == "structured":
            return "Use section headers and bullet points where useful."

        hints = {
            "code": "Output only complete code with no commentary and no duplicated snippets.",
            "email": "Include subject line, greeting, concise body, and sign-off.",
            "letter": "Include greeting, clear body sections, and sign-off.",
            "recipe": "Use title, ingredient list, and numbered steps.",
            "proposal": "Use title, objective, key points, and next steps.",
            "summary": "Use brief heading plus bullet highlights.",
            "post": "Use short hook, key points, and call to action.",
            "message": "Keep concise with clear purpose and ask.",
            "note": "Use brief heading and key bullets.",
        }
        return hints.get(content_type, "Use short paragraphs and bullets when useful.")

    def _build_fallback_write_content(
        self,
        topic: str,
        content_type: str,
        audience: str,
        tone: str,
        length: str,
        constraints: str,
    ) -> str:
        """Provide deterministic, type-aware fallback when AI generation is unavailable."""
        if content_type == "code":
            return (
                "class Solution {\n"
                "public:\n"
                "    // Replace with generated logic for the requested coding task\n"
                "    std::string solve() {\n"
                "        return \"TODO\";\n"
                "    }\n"
                "};"
            )

        if content_type == "email":
            return (
                f"Subject: {topic.title()}\n\n"
                f"Hi {audience},\n\n"
                f"I am writing about {topic}.\n"
                f"Tone: {tone}. Length preference: {length}.\n"
                f"Key point to include: {constraints}.\n\n"
                "Best regards,\n"
                "[Your Name]"
            )

        if content_type == "recipe":
            return (
                f"{topic.title()}\n\n"
                "Ingredients\n"
                "- [Ingredient 1]\n"
                "- [Ingredient 2]\n"
                "- [Ingredient 3]\n\n"
                "Steps\n"
                "1. Prepare ingredients.\n"
                "2. Cook with a " + tone + " style and keep it " + length + ".\n"
                "3. Finish and serve.\n\n"
                f"Notes: {constraints}."
            )

        if content_type in {"letter", "message"}:
            greeting = "Hello" if content_type == "message" else "Dear"
            return (
                f"{greeting} {audience},\n\n"
                f"I wanted to reach out regarding {topic}.\n"
                f"This message uses a {tone} tone and stays {length}.\n"
                f"Important detail: {constraints}.\n\n"
                "Sincerely,\n"
                "[Your Name]"
            )

        return (
            f"{topic.title()}\n\n"
            f"Audience: {audience}\n"
            f"Tone: {tone}\n"
            f"Length: {length}\n\n"
            "Key Points\n"
            f"- {constraints}\n"
            "- Add supporting detail relevant to the request\n"
            "- End with a clear next step"
        )
    
    def _handle_compound_command(self, command: str):
        """Handle multi-step commands like 'open notepad and type hello world'."""

        # Pattern 0: open X and generate content Y
        generate_match = re.search(
            r'(?:open|launch|start)\s+(.+?)\s+(?:and|then)\s+(?:give\s+me|write|draft|compose|create|generate)\s+(.+)',
            command,
            re.IGNORECASE,
        )
        if generate_match:
            app_name = generate_match.group(1).strip()
            request_text = generate_match.group(2).strip()
            return self._start_write_session(app_name, request_text)
        
        # Pattern 1: open X and type Y
        type_match = re.search(
            r'(?:open|launch|start)\s+(.+?)\s+(?:and|then)\s+(?:type|write|enter|input)\s+(.+)',
            command, re.IGNORECASE
        )
        if type_match:
            app_name = type_match.group(1).strip()
            text = type_match.group(2).strip()

            mode, resolved_text = self._classify_typing_payload(text, command)
            if mode == "generative":
                return self._start_write_session(app_name, resolved_text)

            success, msg = self.system_actions.find_and_open_app(app_name)
            if not success:
                return msg
            if self.system_actions.type_text(resolved_text):
                return f"Opened {app_name} and typed your text."
            return f"Opened {app_name} but couldn't type the text."
        
        # Pattern 2: open X and Y (multi-open, but NOT "open X and type Y")
        multi_open_match = re.search(
            r'(?:open|launch|start)\s+(.+?)\s+(?:and|,)\s+(.+)',
            command, re.IGNORECASE
        )
        if multi_open_match:
            apps_raw = command
            # Remove the leading verb
            apps_raw = re.sub(r'^(?:open|launch|start)\s+', '', apps_raw, flags=re.IGNORECASE)
            # Split by 'and' or comma
            app_names = re.split(r'\s+and\s+|\s*,\s*', apps_raw)
            app_names = [a.strip() for a in app_names if a.strip()]
            
            if len(app_names) >= 2:
                results = []
                for app in app_names:
                    success, msg = self.system_actions.find_and_open_app(app)
                    status = "SUCCESS" if success else "FAILED"
                    results.append(f"{app}: {status}")
                    import time as t
                    t.sleep(0.5)  # Small delay between launches
                return f"Opened {', '.join(app_names)}."
        
        # Pattern 3: play X on spotify / play X on youtube
        play_match = re.search(
            r'(?:play|listen to)\s+(.+?)\s+(?:on|in|using)\s+(spotify|youtube)',
            command, re.IGNORECASE
        )
        if play_match:
            query = play_match.group(1).strip()
            platform = play_match.group(2).strip().lower()
            return self._handle_play_command(query, platform)
        
        # Pattern 4: play X (default to YouTube)
        play_generic = re.search(
            r'^(?:play|listen to)\s+(.+)',
            command, re.IGNORECASE
        )
        if play_generic:
            query = play_generic.group(1).strip()
            # If query contains "spotify", use spotify
            if 'spotify' in query.lower():
                query = re.sub(r'\s*(?:on|in|using)?\s*spotify', '', query, flags=re.IGNORECASE).strip()
                return self._handle_play_command(query, 'spotify')
            return self._handle_play_command(query, 'youtube')
        
        return None
    
    def _route_command(self, command: str) -> str:
        """Route processed command to appropriate handler."""

        export_match = re.search(
            r'^(?:export|backup|save)\s+(?:memory|context)(?:\s+to\s+(.+))?$',
            command,
            re.IGNORECASE,
        )
        if export_match:
            requested = export_match.group(1).strip() if export_match.group(1) else ""
            export_path = Path(requested).expanduser() if requested else (Path("data") / "nexus_context_export.json")
            try:
                result_path = self.context_store.export_json(export_path)
                return f"Context exported to: {result_path}"
            except Exception as exc:
                return f"Failed to export context: {exc}"

        import_match = re.search(
            r'^(?:import|restore|load)\s+(?:memory|context)(?:\s+from\s+(.+))?$',
            command,
            re.IGNORECASE,
        )
        if import_match:
            requested = import_match.group(1).strip() if import_match.group(1) else ""
            import_path = Path(requested).expanduser() if requested else (Path("data") / "nexus_context_export.json")
            try:
                count = self.context_store.import_json(import_path, merge=True)
                self._load_persistent_context()
                return f"Imported {count} conversation turns from: {import_path}"
            except Exception as exc:
                return f"Failed to import context: {exc}"

        # Writing request routed to a target app: "give me ... on notepad"
        app_write_match = re.search(
            r'^(?:can\s+(?:you|u)\s+|could\s+you\s+|please\s+)?'
            r'(?:give\s+me|write|draft|compose|create|generate)\s+(.+?)\s+'
            r'(?:on|in)\s+([a-zA-Z0-9 ._-]+)\??$',
            command,
            re.IGNORECASE,
        )
        if app_write_match:
            request_text = app_write_match.group(1).strip()
            app_name = app_write_match.group(2).strip()
            return self._start_write_session(app_name, request_text)
        
        # Time query
        if re.search(r'\b(time|clock)\b', command, re.IGNORECASE):
            # Additional check to ensure it's not "timer"
            if not re.search(r'\btimer\b', command, re.IGNORECASE):
                return self._handle_time_query()
        
        # Date query
        if re.search(r'\b(date|today|day)\b', command, re.IGNORECASE):
            return self._handle_date_query()
        
        # PRIORITY SYSTEM COMMANDS (check before generic open patterns)
        
        # Command Prompt / Terminal
        cmd_patterns = [
            (r'open\s+(?:command\s+)?(?:prompt|cmd|terminal)', False),
            (r'open\s+(?:admin\s+)?(?:command\s+)?(?:prompt|cmd|terminal)\s+(?:as\s+)?(?:admin|administrator)', True),
            (r'launch\s+(?:command\s+)?(?:prompt|cmd|terminal)', False)
        ]
        
        for pattern, admin in cmd_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                if self.system_actions.open_command_prompt(admin):
                    return "Command Prompt opened" + (" as Administrator." if admin else ".")
                return "Sorry, I couldn't open Command Prompt."
        
        # PowerShell
        ps_patterns = [
            (r'open\s+powershell', False),
            (r'open\s+(?:admin\s+)?powershell\s+(?:as\s+)?(?:admin|administrator)', True),
            (r'launch\s+powershell', False)
        ]
        
        for pattern, admin in ps_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                if self.system_actions.open_powershell(admin):
                    return "PowerShell opened" + (" as Administrator." if admin else ".")
                return "Sorry, I couldn't open PowerShell."
        
        # Open folder / file explorer (must come before generic open patterns)
        folder_patterns = [
            (r'open\s+(?:this\s+)?(?:folder|directory|location)', 'current'),
            (r'open\s+current\s+(?:folder|directory|location)', 'current'),
            (r'open\s+file\s+explorer', 'current'),
            (r'open\s+explorer', 'current'),
            (r'open\s+(?:the\s+)?(.+?)\s+folder', None),  # Will extract folder name
            (r'show\s+me\s+(?:the\s+)?(.+?)\s+folder', None),
            (r'go\s+to\s+(?:the\s+)?(.+?)\s+folder', None),
            # Direct folder shortcuts (gallery, downloads, etc.)
            (r'open\s+(desktop|downloads?|documents?|pictures?|music|videos?|gallery|photos?|home|temp|this\s+pc|my\s+computer|program\s+files)', None)
        ]
        
        for pattern, folder_type in folder_patterns:
            folder_match = re.search(pattern, command, re.IGNORECASE)
            if folder_match:
                if folder_type == 'current':
                    if self.system_actions.open_current_location():
                        return "Current folder opened."
                elif folder_match.groups():
                    folder_name = folder_match.group(1).strip()
                    if self.system_actions.open_folder(folder_name):
                        return f"{folder_name.title()} folder opened."
                else:
                    if self.system_actions.open_current_location():
                        return "File Explorer opened."
                return "Sorry, I couldn't open that folder."
        
        # System information
        if re.search(r'(?:show\s+)?(?:system\s+)?(?:info|information)|(?:computer\s+)?(?:specs|specifications)', command, re.IGNORECASE):
            return self.system_actions.show_system_info()
        
        # Current time (enhanced)
        if re.search(r'(?:what\s+)?(?:time|clock)\s+(?:is\s+it)?|current\s+time', command, re.IGNORECASE):
            return self.system_actions.get_current_time()
        
        # Feature 6: Custom Macros (Moved here to prevent conflict with other commands like 'volume')
        save_macro_match = re.search(r'(?:save|create|add) macro\s+(\w+)\s+(?:as|with|:)\s+(.+)', command, re.IGNORECASE)
        if save_macro_match:
            name = save_macro_match.group(1)
            commands_str = save_macro_match.group(2)
            cmds = [c.strip() for c in commands_str.split(',') if c.strip()]
            return self.system_actions.save_macro(name, cmds)
        
        run_macro_match = re.search(r'(?:run|execute|do) (?:macro |my )?(\w+)(?:\s+routine|\s+macro)?$', command, re.IGNORECASE)
        if run_macro_match:
            name = run_macro_match.group(1)
            cmds = self.system_actions.get_macro(name)
            if cmds:
                return self._start_macro_execution(name, cmds)
            return f"Macro '{name}' not found. Say 'list macros' to see saved macros."
        
        if re.search(r'(?:list|show|my) macros?', command, re.IGNORECASE):
            return self.system_actions.list_macros()
        
        delete_macro_match = re.search(r'(?:delete|remove) macro\s+(\w+)', command, re.IGNORECASE)
        if delete_macro_match:
            return self.system_actions.delete_macro(delete_macro_match.group(1))

        # SYSTEM CONTROLS (must come before generic open patterns)
        
        # Volume control
        volume_patterns = [
            (r'(?:set |change |adjust )(?:the\s+)?volume\s+(?:to\s+)?(\d+)(?:%)?', 'set'),
            (r'volume\s+(?:to\s+)?(\d+)(?:%)?', 'set'),
            (r'(?:turn\s+)?volume\s+up|(?:increase|raise)\s+volume|make\s+(?:it\s+)?louder', 'up'),
            (r'(?:turn\s+)?volume\s+down|(?:decrease|lower)\s+volume|make\s+(?:it\s+)?quieter', 'down'),
            (r'mute\s+volume|volume\s+mute|mute(?:\s+sound)?', 'mute'),
            (r'unmute\s+volume|volume\s+unmute|unmute(?:\s+sound)?', 'unmute')
        ]
        
        for pattern, action in volume_patterns:
            volume_match = re.search(pattern, command, re.IGNORECASE)
            if volume_match:
                if action == 'set' and volume_match.group(1):
                    volume_level = int(volume_match.group(1))
                    if 0 <= volume_level <= 100:
                        if self.system_actions.control_volume(action, volume_level):
                            return f"Volume set to {volume_level}%."
                    else:
                        return "Volume must be between 0 and 100."
                else:
                    if self.system_actions.control_volume(action):
                        return f"Volume {action}."
                return "Sorry, I couldn't control the volume right now."
        
        # Brightness control
        brightness_patterns = [
            (r'(?:set |change |adjust )(?:the\s+)?brightness\s+(?:to\s+)?(\d+)(?:%)?', 'set'),
            (r'brightness\s+(?:to\s+)?(\d+)(?:%)?', 'set'),
            (r'(?:turn\s+)?brightness\s+up|(?:increase|raise)\s+brightness|make\s+(?:it\s+)?brighter', 'up'),
            (r'(?:turn\s+)?brightness\s+down|(?:decrease|lower)\s+brightness|make\s+(?:it\s+)?dimmer', 'down'),
            (r'open\s+brightness(?:\s+control)?(?:\s+settings)?$', 'redirect_check')
        ]
        
        for pattern, action in brightness_patterns:
            brightness_match = re.search(pattern, command, re.IGNORECASE)
            if brightness_match:
                if action == 'redirect_check':
                    # Handle "open brightness" commands - check if there's a specific level
                    if brightness_match.group(1):
                        brightness_level = int(brightness_match.group(1))
                        if 0 <= brightness_level <= 100:
                            if self.system_actions.control_brightness('set', brightness_level):
                                return f"Brightness set to {brightness_level}%."
                        else:
                            return "Brightness must be between 0 and 100."
                    else:
                        # Just "open brightness" - provide helpful response
                        return "I can help you control brightness. Try saying 'brightness up', 'brightness down', or 'set brightness to 50'."
                elif action == 'set' and brightness_match.group(1):
                    brightness_level = int(brightness_match.group(1))
                    if 0 <= brightness_level <= 100:
                        if self.system_actions.control_brightness(action, brightness_level):
                            return f"Brightness set to {brightness_level}%."
                    else:
                        return "Brightness must be between 0 and 100."
                else:
                    if self.system_actions.control_brightness(action):
                        return f"Brightness {action}."
                return "Sorry, I couldn't control brightness right now."
        
        # ─── NEW FEATURES ─────────────────────────────────────────
        
        # Feature 1: Clipboard Intelligence
        if re.search(r'(?:what(?:\'?s| is| did i) (?:in|on) (?:my )?clipboard|read clipboard|show clipboard|what did i copy)', command, re.IGNORECASE):
            text = self.system_actions.clipboard_read()
            if len(text) > 200:
                return f"📋 Clipboard ({len(text)} chars): {text[:200]}..."
            return f"📋 Clipboard: {text}"
        
        if re.search(r'^(?:copy that|copy this|copy selection)$', command, re.IGNORECASE):
            if self.system_actions.clipboard_copy():
                return "📋 Copied to clipboard."
            return "Could not copy."
        
        if re.search(r'^paste$|^paste (?:that|it|here)$', command, re.IGNORECASE):
            if self.system_actions.clipboard_paste():
                return "📋 Pasted."
            return "Could not paste."
        
        clipboard_summarize = re.search(r'summarize (?:what i|my|the) (?:copied|clipboard|selection)', command, re.IGNORECASE)
        if clipboard_summarize:
            text = self.system_actions.clipboard_read()
            if text and text != "(clipboard is empty)":
                if self.ai_processor and self.ai_processor.is_available:
                    summary = self.ai_processor.process_with_ai(f"Summarize this in 2-3 sentences: {text[:1000]}", "friendly")
                    return f"📋 Summary: {summary}"
                return f"📋 Clipboard has {len(text)} characters. AI not available for summarization."
            return "Clipboard is empty."
        
        # Feature 2: Timers & Reminders
        timer_match = re.search(r'(?:set |start )?(?:a )?timer\s+(?:for\s+)?(\d+)\s*(second|sec|minute|min|hour|hr)s?', command, re.IGNORECASE)
        if timer_match:
            amount = int(timer_match.group(1))
            unit = timer_match.group(2).lower()
            if unit in ['minute', 'min']:
                seconds = amount * 60
            elif unit in ['hour', 'hr']:
                seconds = amount * 3600
            else:
                seconds = amount
            return self.system_actions.set_timer(seconds)
        
        reminder_match = re.search(r'remind (?:me )?(?:to |about )?(.+?)(?:\s+in\s+(\d+)\s*(minute|min|hour|hr)s?)', command, re.IGNORECASE)
        if reminder_match:
            message = reminder_match.group(1).strip()
            amount = int(reminder_match.group(2))
            unit = reminder_match.group(3).lower()
            minutes = amount if unit in ['minute', 'min'] else amount * 60
            return self.system_actions.set_reminder(minutes, message)
        
        # Feature 3: Screenshot
        if re.search(r'(?:take |capture )?(?:a )?screenshot|screen\s*(?:shot|cap|capture)|print\s*screen|snap\s*(?:the\s+)?screen', command, re.IGNORECASE):
            return self.system_actions.take_screenshot()
        
        # Feature 4: System Stats
        if re.search(r'(?:how much |what(?:\'?s| is) (?:my |the )?)?battery|battery (?:level|percentage|status|life)', command, re.IGNORECASE):
            return self.system_actions.get_battery_info()
        
        if re.search(r'(?:cpu|ram|memory)\s*(?:usage|status|stats)?|how much (?:ram|memory)|system (?:load|usage|stats)', command, re.IGNORECASE):
            return self.system_actions.get_cpu_ram_usage()
        
        if re.search(r'(?:what(?:\'?s| is) (?:my )?)?\bip\b\s*(?:address)?|my ip|show ip', command, re.IGNORECASE):
            return self.system_actions.get_ip_address()
        
        if re.search(r'(?:disk|storage|drive)\s*(?:space|usage|status|info)?|how much (?:space|storage)', command, re.IGNORECASE):
            return self.system_actions.get_disk_space()
        
        if re.search(r'(?:what(?:\'?s| is) (?:my )?)?wifi|wi-fi|network\s*name|ssid|which network|connected to what', command, re.IGNORECASE):
            return self.system_actions.get_wifi_name()
        

        # Feature 7: File Search
        find_file_match = re.search(r'(?:find|search for|where(?:\'?s| is)) (?:my |the |a )?(?:file )?(?:named |called )?["\']?(.+?)["\']?$', command, re.IGNORECASE)
        if find_file_match:
            query = find_file_match.group(1).strip()
            if query and len(query) > 1:
                return self.system_actions.search_files(query)
        
        if re.search(r'(?:open |show )?(?:the )?latest (?:download|downloaded file)', command, re.IGNORECASE):
            return self.system_actions.open_latest_download()
        
        # Feature 8: Weather
        weather_match = re.search(r'(?:what(?:\'?s| is) the )?weather\s*(?:in\s+(.+?))?$|(?:will it |is it going to )rain', command, re.IGNORECASE)
        if weather_match:
            city = weather_match.group(1).strip() if weather_match.group(1) else ""
            return self.system_actions.get_weather(city)
        
        # Feature 11: Smart Window Snapping
        snap_match = re.search(r'(?:put|snap|move|place)\s+(?:(.+?)\s+)?(?:to |on )?(?:the )?(left|right)(?:\s+(?:half|side))?', command, re.IGNORECASE)
        if snap_match:
            app_name = snap_match.group(1) if snap_match.group(1) else None
            position = snap_match.group(2).lower()
            # Clean up app name
            if app_name:
                app_name = app_name.strip()
                if app_name.lower() in ['this', 'the', 'current', 'this window', 'it']:
                    app_name = None
            return self.system_actions.snap_window(position, app_name)
        
        snap_full = re.search(r'(?:make|set)\s+(?:(.+?)\s+)?(?:full\s*screen|maximized?)', command, re.IGNORECASE)
        if snap_full:
            app_name = snap_full.group(1) if snap_full.group(1) else None
            if app_name and app_name.lower() in ['this', 'the', 'it', 'current']:
                app_name = None
            return self.system_actions.snap_window('fullscreen', app_name)
        
        # GENERIC OPEN PATTERNS (after specific system commands)
        
        # Open application/website - Enhanced patterns
        open_patterns = [
            r'open\s+(.+)',
            r'launch\s+(.+)',
            r'start\s+(.+)',
            r'can you open\s+(.+)',
            r'please open\s+(.+)',
            r'open\s+(?:the\s+)?(.+)\s+(?:for me|please)',
            r'go to\s+(.+)',
            r'visit\s+(.+)'
        ]
        
        for pattern in open_patterns:
            open_match = re.match(pattern, command, re.IGNORECASE)
            if open_match:
                app_name = open_match.group(1).strip()
                # Clean up common words from the end
                app_name = re.sub(r'\s+(?:for me|please|app|application|website)$', '', app_name, flags=re.IGNORECASE)
                return self._handle_open_command(app_name)
        
        # Close application - Enhanced patterns
        close_patterns = [
            r'close\s+(.+)',
            r'quit\s+(.+)',
            r'exit\s+(.+)',
            r'stop\s+(.+)',
            r'kill\s+(.+)',
            r'shut down\s+(.+)',
            r'turn off\s+(.+)',
            r'end\s+(.+)',
            r'terminate\s+(.+)',
            r'can you close\s+(.+)',
            r'please close\s+(.+)',
            r'close\s+(?:the\s+)?(.+)\s+(?:app|application|program)',
            r'stop\s+(?:the\s+)?(.+)\s+(?:app|application|program)',
            r'shut\s+(?:down\s+)?(?:the\s+)?(.+)\s+(?:app|application|program)',
        ]
        
        for pattern in close_patterns:
            close_match = re.match(pattern, command, re.IGNORECASE)
            if close_match:
                app_name = close_match.group(1).strip()
                # Clean up common words from the app name
                app_name = re.sub(r'\s+(?:app|application|program|for me|please)$', '', app_name, flags=re.IGNORECASE)
                return self._handle_close_command(app_name)
        
        # Web search - Enhanced patterns for natural language
        search_patterns = [
            r'search\s+for\s+(.+)',
            r'search\s+(.+)',
            r'can you search\s+(?:for\s+)?(.+)',
            r'please search\s+(?:for\s+)?(.+)',
            r'search\s+(?:the\s+)?following\s+(.+)',
            r'look up\s+(.+)',
            r'find\s+(?:information\s+(?:about|on)\s+)?(.+)',
            r'google\s+(.+)'
        ]
        
        for pattern in search_patterns:
            search_match = re.match(pattern, command, re.IGNORECASE)
            if search_match:
                query = search_match.group(1).strip()
                if self.system_actions.search_web(query):
                    return f"Searching for '{query}' on Google."
                return f"Sorry, I couldn't search for '{query}' right now."
        
        # Window management
        window_patterns = [
            (r'minimize\s+all\s+windows|show\s+desktop', 'minimize_all'),
            (r'maximize\s+(?:current\s+)?window', 'maximize_window'),
            (r'minimize\s+(?:current\s+)?window', 'minimize_window'),
            (r'show\s+desktop|hide\s+all\s+windows', 'show_desktop')
        ]
        
        for pattern, action in window_patterns:
            if re.search(pattern, command, re.IGNORECASE):
                if self.system_actions.manage_windows(action):
                    action_responses = {
                        'minimize_all': 'All windows minimized.',
                        'maximize_window': 'Current window maximized.',
                        'minimize_window': 'Current window minimized.',
                        'show_desktop': 'Showing desktop.'
                    }
                    return action_responses.get(action, 'Window management completed.')
                return "Sorry, I couldn't manage windows right now."
        
        # Screen lock
        if re.search(r'lock\s+(?:the\s+)?screen|lock\s+computer', command, re.IGNORECASE):
            if self.system_actions.lock_screen():
                return "Locking the screen."
            return "Sorry, I couldn't lock the screen."
        
        # Joke request
        if any(word in command for word in ['joke', 'funny', 'humor']):
            return self._handle_joke_request()
        
        # Exit commands
        if any(word in command for word in ['stop', 'exit', 'quit', 'goodbye', 'bye']):
            return "Goodbye! It was nice helping you."
        
        # Help request
        if any(word in command for word in ['help', 'what can you do', 'commands']):
            return self._handle_help_request()
        
        # Default response for unrecognized commands
        return self._handle_unknown_command(command)
    
    def _handle_time_query(self) -> str:
        """Handle time-related queries."""
        current_time = time.strftime('%I:%M %p')
        return f"The current time is {current_time}."
    
    def _handle_date_query(self) -> str:
        """Handle date-related queries."""
        current_date = time.strftime('%A, %B %d, %Y')
        return f"Today is {current_date}."
    
    def _handle_open_command(self, app_name: str) -> str:
        """Handle application opening — universal app discovery first, websites second."""
        app_lower = app_name.lower().strip()
        
        # Try universal app discovery FIRST (whitelist -> Start Menu -> PATH -> registry)
        # This prevents "google chrome" from matching the "google" website shortcut
        success, message = self.system_actions.find_and_open_app(app_lower)
        if success:
            return message
        
        # If app not found, check website shortcuts
        website_shortcuts = {
            'youtube': 'https://youtube.com',
            'google': 'https://google.com',
            'gmail': 'https://gmail.com',
            'github': 'https://github.com',
            'stackoverflow': 'https://stackoverflow.com',
            'stack overflow': 'https://stackoverflow.com',
            'twitter': 'https://twitter.com',
            'reddit': 'https://reddit.com',
            'chatgpt': 'https://chat.openai.com',
            'whatsapp': 'https://web.whatsapp.com',
            'linkedin': 'https://linkedin.com',
            'instagram': 'https://instagram.com',
            'facebook': 'https://facebook.com',
        }
        
        if app_lower in website_shortcuts:
            if self.system_actions.open_website(website_shortcuts[app_lower]):
                return f"Opening {app_name.title()}."
            return f"Sorry, I couldn't open {app_name}."
        
        # Only try as website if it looks like a URL
        if '.' in app_name or app_lower.endswith(('.com', '.org', '.net', '.io', '.dev', '.co')):
            if self.system_actions.open_website(app_name):
                return f"Opening {app_name} in your browser."
        
        return message
    
    def _handle_play_command(self, query: str, platform: str) -> str:
        """Handle play commands for Spotify and YouTube."""
        import urllib.parse
        encoded = urllib.parse.quote(query)
        
        if platform == 'spotify':
            # Try Spotify URI scheme first (opens desktop app)
            spotify_uri = f"spotify:search:{encoded}"
            try:
                import os
                os.startfile(spotify_uri)
                return f"Playing '{query}' on Spotify."
            except Exception:
                # Fallback to web
                url = f"https://open.spotify.com/search/{encoded}"
                if self.system_actions.open_website(url):
                    return f"Searching for '{query}' on Spotify."
                return f"Couldn't open Spotify. Make sure it's installed."
        
        elif platform == 'youtube':
            results = self.system_actions.search_youtube_videos(query, limit=3, prefer_music=True)
            if results:
                self.pending_play_selection = {
                    "query": query,
                    "results": results,
                    "created_at": time.time(),
                }
                return self._format_youtube_choices(query, results)

            url = f"https://www.youtube.com/results?search_query={encoded}"
            if self.system_actions.open_url_in_brave(url):
                return f"I couldn't fetch top results right now, so I opened YouTube search for '{query}' in Brave."
            return "I couldn't fetch YouTube results or open Brave."
        
        return f"Sorry, I don't know how to play on {platform}."

    def _format_youtube_choices(self, query: str, results: List[Dict[str, str]]) -> str:
        """Format top YouTube results and ask the user to choose one."""
        lines = [f"Found top YouTube matches for '{query}':"]
        for idx, result in enumerate(results, start=1):
            title = result.get("title", "Untitled")
            channel = result.get("channel", "Unknown channel")
            duration = result.get("duration", "")
            duration_suffix = f" ({duration})" if duration else ""
            lines.append(f"{idx}. {title} - {channel}{duration_suffix}")
        lines.append("Reply with 1, 2, or 3 to play in Brave.")
        return "\n".join(lines)
    
    def _handle_close_command(self, app_name: str) -> str:
        """Handle application closing commands."""
        if self.system_actions.close_application(app_name):
            return f"Closing {app_name}."
        
        if not self.system_actions.is_app_closeable(app_name):
            return f"Sorry, I can't close '{app_name}'. It's either not running or not in my closeable apps list."
        
        return f"I tried to close {app_name}, but it might not have been running."
    
    def _handle_joke_request(self) -> str:
        """Handle joke requests."""
        joke = self.jokes[self.joke_index]
        self.joke_index = (self.joke_index + 1) % len(self.jokes)
        return joke

    def _handle_capability_or_identity_query(self, user_input: str) -> Optional[str]:
        """Handle conversational capability/identity prompts with deterministic responses."""
        if not self._is_capability_or_identity_query(user_input):
            return None
        return self._handle_help_request()

    def _is_capability_or_identity_query(self, text: str) -> bool:
        """Detect capability or identity questions that should not be routed as system commands."""
        normalized = text.lower().strip()
        if not normalized:
            return False

        patterns = [
            r'\bwhat\s+can\s+(?:you|u)\s+(?:do|help\s+me\s+with|help\s+with)\b',
            r'\bhow\s+can\s+(?:you|u)\s+help(?:\s+me)?\b',
            r'\bwho\s+are\s+you\b',
            r'\bwhat\s+are\s+you\b',
            r'\bwhat\s+is\s+nexus(?:\s+ai)?\b',
            r'\bwhat\s+do\s+you\s+do\b',
            r'\btell\s+me\s+what\s+you\s+can\s+do\b',
            r'\b(?:your|ur)\s+capabilities\b',
            r'\bcan\s+(?:you|u)\s+help\s+me\b',
        ]
        return any(re.search(pattern, normalized, re.IGNORECASE) for pattern in patterns)
    
    def _handle_help_request(self) -> str:
        """Handle help requests."""
        ai_status = "disabled"
        if self.ai_processor and self.ai_processor.is_available:
            ai_name = getattr(self.ai_processor, "model_name", "unknown model")
            ai_status = f"active ({ai_name})"

        return f"""I am Nexus AI, your desktop assistant.
AI mode: {ai_status}

I can help you with:
• Apps: "open [app]", "close [app]", "switch to [app]"
• Clipboard: "copy that", "paste", "read clipboard", "summarize clipboard"
• Utility: "set timer for 5 mins", "remind me to... in 10 mins"
• System: "take screenshot", "battery status", "cpu usage", "my ip"
• Windows: "snap left", "snap right", "maximize window"
• Files: "find file [name]", "open latest download"
• Macros: "save macro [name] as...", "run macro [name]"
• History: "repeat", "last command", "history"
• Install: "install vscode" -> "option 1" -> "confirm"
• Safety: "confirm", "cancel" for risky actions
• Media: "play [song/video]" -> choose 1/2/3 to play in Brave
• Context: "export memory", "import memory"
• Settings: "enable tts", "disable tts", "volume up", "brightness 50%"
        
Try speaking naturally, for example:
• "what can you help me with"
• "open vscode and type meeting notes"
• "install python"
• "play lo-fi on youtube""" 
    
    def _handle_unknown_command(self, command: str) -> str:
        """Handle unrecognized commands."""
        # Try AI-powered response if available
        if self.ai_processor and self.ai_processor.is_available and not self._is_command_like_input(command):
            ai_response = self.ai_processor.generate_response(
                command, 
                "You're a voice assistant. Keep responses brief and helpful."
            )
            if ai_response:
                return ai_response

        suggestions = self._suggest_commands(command)
        if suggestions:
            lines = [
                "I couldn't match that command.",
                "Did you mean:",
            ]
            for suggestion in suggestions:
                lines.append(f"• {suggestion}")
            return "\n".join(lines)
        
        return """I didn't understand that command. Try:
• "open [app name]" - to launch applications
• "close [app name]" - to close applications  
• "what's the time?" - for current time
• "search for [topic]" - to search the web
• "tell me a joke" - for entertainment
• "help" - to see all commands"""

    def _suggest_commands(self, command: str) -> List[str]:
        """Return up to three command suggestions for unknown input."""
        candidates = [
            "help",
            "what can you do",
            "open notepad",
            "close chrome",
            "search for weather today",
            "what time is it",
            "what is the date",
            "set timer for 5 minutes",
            "remind me to drink water in 30 minutes",
            "take screenshot",
            "battery status",
            "cpu usage",
            "my ip",
            "open downloads folder",
            "find file resume",
            "open latest download",
            "save macro morning as open chrome, open vscode",
            "run macro morning",
            "list macros",
            "install vscode",
            "enable tts",
            "disable tts",
        ]
        normalized = command.lower().strip()
        matches = difflib.get_close_matches(normalized, candidates, n=3, cutoff=0.3)

        if matches:
            return matches

        keyword_matches = [c for c in candidates if any(word in c for word in normalized.split()[:3])]
        return keyword_matches[:3]

    def _is_command_like_input(self, text: str) -> bool:
        """Heuristic classifier to separate command intents from conversational chat."""
        normalized = text.lower().strip()
        if not normalized:
            return False

        if self._is_capability_or_identity_query(normalized):
            return False

        conversational_patterns = [
            r'^hi$|^hello$|^hey$',
            r'how are you',
            r'who are you',
            r'what can you do',
            r'what can u do',
            r'what can you help me with',
            r'what can u help me with',
            r'how can you help me',
            r'how can u help me',
            r'can you sing',
            r'let\'s talk',
            r'tell me about yourself',
        ]
        if any(re.search(pattern, normalized) for pattern in conversational_patterns):
            return False

        command_markers = [
            'open ', 'close ', 'search ', 'find ', 'install ', 'set ',
            'volume', 'brightness', 'timer', 'remind', 'screenshot',
            'battery', 'cpu', 'ip', 'wifi', 'macro', 'history', 'help',
            'lock ', 'snap ', 'maximize', 'minimize', 'play ',
        ]
        return any(marker in normalized for marker in command_markers)
    
    def get_available_commands(self) -> dict:
        """Get information about available commands."""
        apps_info = self.system_actions.get_available_apps()
        
        return {
            'openable_apps': apps_info['openable'],
            'closeable_apps': apps_info['closeable'],
            'basic_commands': [
                'what\'s the time', 'what\'s the date', 'tell me a joke',
                'search for [query]', 'help', 'stop'
            ],
            'command_examples': [
                'install vscode',
                'option 1',
                'confirm',
                'cancel',
                'save macro morning as open chrome, open vscode',
                'run macro morning',
                'list macros',
                'set timer for 10 minutes',
                'take screenshot',
                'battery status',
                'export memory',
                'import memory',
            ],
            'categories': {
                'Install': ['install [package]', 'option [number]', 'confirm install [number]', 'cancel'],
                'Macros': ['save macro [name] as ...', 'run macro [name]', 'list macros', 'delete macro [name]'],
                'System': ['volume up', 'brightness 50', 'lock screen', 'show desktop'],
                'Context': ['export memory', 'import memory', 'backup memory to data/file.json'],
                'Discovery': ['help', 'what can you do', 'history'],
            },
            'ai_enabled': self.ai_processor.is_available if self.ai_processor else False
        }
