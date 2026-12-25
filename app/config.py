"""Settings come from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    vapi_secret: str = ""
    call_log_path: Path = Path("logs/calls.jsonl")
    make_webhook_url: str = ""

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            vapi_secret=os.getenv("VAPI_SERVER_SECRET", ""),
            call_log_path=Path(os.getenv("CALL_LOG_PATH", "logs/calls.jsonl")),
            make_webhook_url=os.getenv("MAKE_WEBHOOK_URL", ""),
        )
