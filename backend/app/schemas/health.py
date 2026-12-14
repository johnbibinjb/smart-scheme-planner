"""Response schema for the liveness endpoint."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Public liveness payload. Never include configuration or secrets here."""

    status: Literal["ok"] = "ok"
    service: str = Field(examples=["schemewise-api"])
    version: str = Field(examples=["0.1.0"])
    environment: Literal["development", "test", "production"]
