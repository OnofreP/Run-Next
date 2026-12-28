from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


RaceStatus = Literal[
    "pending",
    "active",
    "finished",
    "cancelled",
]


# Datos necesarios para crear una carrera.
class RaceCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    distance_m: int = Field(
        gt=0,
        le=2147483647,
        strict=True,
    )

    route_id: UUID | None = None
    scheduled_at: AwareDatetime | None = None


# Configuracion modificable antes de iniciar.
class RaceUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    distance_m: int | None = Field(
        default=None,
        gt=0,
        le=2147483647,
        strict=True,
    )

    route_id: UUID | None = None
    scheduled_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError(
                "No se proporcionaron campos"
            )

        for field in ("name", "distance_m"):
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"El campo {field} no puede ser nulo"
                )

        return self


class RaceResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    event_id: UUID
    route_id: UUID | None
    name: str
    distance_m: int
    status: RaceStatus
    scheduled_at: datetime | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class RaceListResponse(BaseModel):
    items: list[RaceResponse]
    total: int
    limit: int
    offset: int
