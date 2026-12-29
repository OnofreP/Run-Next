from datetime import timezone
from typing import Literal
from uuid import UUID

from pydantic import (AwareDatetime, BaseModel, ConfigDict, Field, SecretStr,
                      field_validator, model_validator)


class StationPairRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    installation_id: UUID
    device_secret: SecretStr
    code: SecretStr
    name: str = Field(min_length=1, max_length=150)
    type: Literal["mobile", "tablet", "station"]
    platform: str | None = Field(default=None, max_length=50)
    app_version: str | None = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Nombre obligatorio")
        return value



class ManualPassRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID
    race_id: UUID
    checkpoint_id: UUID
    assignment_id: UUID
    bib: int = Field(ge=1, le=999999999, strict=True)
    captured_at: AwareDatetime
    monotonic_ms: int | None = Field(default=None, ge=0, le=9223372036854775807, strict=True)
    clock_session_id: UUID | None = None
    clock_offset_ms: int | None = Field(default=None, ge=-10000, le=10000, strict=True)
    clock_uncertainty_ms: int | None = Field(default=None, ge=0, le=60000, strict=True)

    @field_validator("captured_at")
    @classmethod
    def utc_capture(cls, value):
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def clock_pairs(self):
        if (self.monotonic_ms is None) != (self.clock_session_id is None):
            raise ValueError("Reloj monotónico y sesión deben informarse juntos")
        if (self.clock_offset_ms is None) != (self.clock_uncertainty_ms is None):
            raise ValueError("Desfase e incertidumbre deben informarse juntos")
        return self
