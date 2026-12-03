"""Common response envelope (§2). Every API route and MCP tool returns one of these."""
from __future__ import annotations

import time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app import clock
from app.settings import S

Status = Literal["ok", "unmatched", "needs_human", "error"]


class Source(BaseModel):
    type: str
    id: str
    ref: str | None = None
    timestamp: str | None = None
    snapshot_url: str | None = None
    offset_s: float | None = None


class ModelInfo(BaseModel):
    # extra fields (e.g. Amber chat's token usage) appear only when set, so tool outputs keep their exact shape
    model_config = ConfigDict(extra="allow")

    models: list[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    cost_usd: float = 0.0


class Envelope(BaseModel):
    status: Status
    answer: str
    data: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_factors: dict[str, Any] = Field(default_factory=dict)
    needs_human: bool = False
    human_action: str | None = None
    sources: list[Source] = Field(default_factory=list)
    model_info: ModelInfo = Field(default_factory=ModelInfo)
    generated_at: str = Field(default_factory=lambda: clock.iso(clock.now()) or "")

    @model_validator(mode="after")
    def _rules(self) -> "Envelope":
        if self.status == "ok" and not self.sources:
            raise ValueError("sources must not be empty when status == 'ok'")
        if self.needs_human and not self.human_action:
            raise ValueError("needs_human requires human_action")
        return self


def gate(confidence: float) -> Status:
    """Map a computed confidence to a status using the configured thresholds."""
    if confidence >= float(S("thresholds.auto_confirm", 0.9)):
        return "ok"
    if confidence >= float(S("thresholds.ask_human", 0.6)):
        return "needs_human"
    return "unmatched"


def env(
    status: Status,
    answer: str,
    *,
    data: dict[str, Any] | None = None,
    confidence: float,
    factors: dict[str, Any] | None = None,
    human_action: str | None = None,
    sources: list[dict[str, Any] | Source] | None = None,
    models: list[str] | None = None,
    started: float | None = None,
    cost_usd: float = 0.0,
) -> Envelope:
    srcs = [s if isinstance(s, Source) else Source(**s) for s in (sources or [])]
    needs_human = status == "needs_human" or human_action is not None and status != "ok"
    latency = (time.perf_counter() - started) * 1000 if started else 0.0
    return Envelope(
        status=status,
        answer=answer,
        data=data or {},
        confidence=round(max(0.0, min(1.0, confidence)), 3),
        confidence_factors=factors or {},
        needs_human=needs_human,
        human_action=human_action if needs_human else None,
        sources=srcs,
        model_info=ModelInfo(models=models or ["rules"], latency_ms=round(latency, 2), cost_usd=cost_usd),
    )


def error(answer: str, **kw: Any) -> Envelope:
    return env("error", answer, confidence=0.0, **kw)
