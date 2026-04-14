import time
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, model_validator

class EventMetadata(BaseModel):
    file: Optional[str] = None
    status: Optional[Literal["success", "failure"]] = "success"

class AgentEvent(BaseModel):
    session_id: str = "unknown-session"
    timestamp: float = Field(default_factory=time.time)
    step: int = 0
    action: Literal["read_file","write_file","run_command","llm_call"] = "llm_call"
    input: Optional[str] = ""
    output: Optional[str] = ""
    metadata: Optional[EventMetadata] = Field(default_factory=EventMetadata)

    @model_validator(mode="before")
    @classmethod
    def normalize_payload(cls, data: Any):
        if not isinstance(data, dict):
            data = {}

        session_id = data.get("session_id")
        if not isinstance(session_id, str) or not session_id.strip():
            data["session_id"] = "unknown-session"

        try:
            data["timestamp"] = float(data.get("timestamp", time.time()))
        except (TypeError, ValueError):
            data["timestamp"] = time.time()

        try:
            data["step"] = int(data.get("step", 0))
        except (TypeError, ValueError):
            data["step"] = 0

        valid_actions = {"read_file", "write_file", "run_command", "llm_call"}
        action = data.get("action")
        if action not in valid_actions:
            data["action"] = "llm_call"

        data["input"] = "" if data.get("input") is None else str(data.get("input"))
        data["output"] = "" if data.get("output") is None else str(data.get("output"))

        metadata = data.get("metadata")
        if metadata is None or not isinstance(metadata, dict):
            data["metadata"] = {}

        return data