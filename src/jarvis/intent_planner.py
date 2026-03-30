"""
NEXUS AI Intent Planner
=======================

Structured intent plan object used by the command processor.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class IntentPlan:
    """A normalized action plan produced by AI interpretation."""

    intent_type: str
    normalized_command: str
    confidence: float
    risky: bool = False
    target_app: Optional[str] = None
    payload: Optional[str] = None
    platform: Optional[str] = None
    user_facing_reason: str = ""

    @property
    def is_valid(self) -> bool:
        return bool(self.intent_type and self.confidence >= 0.0)
