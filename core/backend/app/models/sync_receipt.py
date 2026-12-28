from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# Confirmaciones definitivas emitidas por el nucleo.
class SyncReceipt(Base):
    __tablename__ = "sync_receipts"

    __table_args__ = (
        ForeignKeyConstraint(
            ["device_id", "passage_id"],
            ["passage_events.device_id", "passage_events.id"],
            name="fk_receipts_passage_origin",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "device_id",
            "message_id",
            name="uq_receipts_device_message",
        ),
        CheckConstraint(
            "message_type IN ('passage', 'route')",
            name="ck_receipts_message_type",
        ),
        CheckConstraint(
            "transport IN ('direct', 'relay')",
            name="ck_receipts_transport",
        ),
        CheckConstraint(
            "payload_hash ~ '^[0-9a-f]{64}$'",
            name="ck_receipts_payload_hash",
        ),
        CheckConstraint(
            "(message_type = 'passage' "
            "AND passage_id IS NOT NULL "
            "AND route_id IS NULL "
            "AND message_id = passage_id) "
            "OR "
            "(message_type = 'route' "
            "AND route_id IS NOT NULL "
            "AND passage_id IS NULL "
            "AND message_id = route_id)",
            name="ck_receipts_reference",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    device_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "devices.id",
            name="fk_receipts_device",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )

    # UUID original generado por el dispositivo.
    message_id: Mapped[UUID] = mapped_column(
        Uuid,
        nullable=False,
    )

    message_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    passage_id: Mapped[UUID | None] = mapped_column(
        Uuid,
    )

    route_id: Mapped[UUID | None] = mapped_column(
        Uuid,
        ForeignKey(
            "routes.id",
            name="fk_receipts_route",
            ondelete="RESTRICT",
        ),
    )

    # Huella del contenido original del mensaje.
    payload_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    # Medio por el cual llego al nucleo.
    transport: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    confirmed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
