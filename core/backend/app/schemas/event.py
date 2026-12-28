from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


EventStatus = Literal[
    "draft",
    "scheduled",
    "active",
    "finished",
    "cancelled",
]


# Validacion de las zonas horarias.
def validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Zona horaria no valida")

    return value


# Datos necesarios para crear un evento.
class EventCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(
        min_length=1,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=5000,
    )

    location: str | None = Field(
        default=None,
        max_length=250,
    )

    timezone: str = Field(
        default="America/Mexico_City",
        min_length=1,
        max_length=64,
    )

    scheduled_at: AwareDatetime | None = None

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return validate_timezone(value)


# Datos que se pueden modificar.
class EventUpdate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )

    description: str | None = Field(
        default=None,
        max_length=5000,
    )

    location: str | None = Field(
        default=None,
        max_length=250,
    )

    timezone: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
    )

    scheduled_at: AwareDatetime | None = None

    @field_validator("timezone")
    @classmethod
    def check_timezone(
        cls,
        value: str | None,
    ) -> str | None:
        if value is None:
            return value

        return validate_timezone(value)

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError(
                "No se proporcionaron campos para actualizar"
            )

        for field in ("name", "timezone"):
            if (
                field in self.model_fields_set
                and getattr(self, field) is None
            ):
                raise ValueError(
                    f"El campo {field} no puede ser nulo"
                )

        return self


# Informacion que devuelve la API.
class EventResponse(BaseModel):
    model_config = ConfigDict(
        from_attributes=True,
    )

    id: UUID
    name: str
    description: str | None
    location: str | None
    timezone: str
    scheduled_at: datetime | None
    status: EventStatus
    created_at: datetime
    updated_at: datetime


# Respuesta paginada.
class EventListResponse(BaseModel):
    items: list[EventResponse]
    total: int
    limit: int
    offset: int
