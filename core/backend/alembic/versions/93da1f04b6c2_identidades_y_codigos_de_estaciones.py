"""Identidades persistentes y codigos temporales de estaciones."""

from alembic import op
import sqlalchemy as sa

revision = "93da1f04b6c2"
down_revision = "edd5fda775bf"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "station_installations",
        sa.Column("installation_id", sa.Uuid(), nullable=False),
        sa.Column("device_id", sa.Uuid(), nullable=False),
        sa.Column("secret_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("installation_id"),
        sa.UniqueConstraint("device_id"),
        sa.UniqueConstraint("secret_hash"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"],
                                name="fk_station_installations_device", ondelete="RESTRICT"),
        sa.CheckConstraint("secret_hash ~ '^[0-9a-f]{64}$'",
                           name="ck_station_installations_hash"),
        sa.CheckConstraint("revoked_at IS NULL OR revoked_at >= created_at",
                           name="ck_station_installations_revoked_at"),
    )
    op.create_table(
        "station_pairing_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("code_hash", sa.String(64), nullable=False),
        sa.Column("race_id", sa.Uuid(), nullable=False),
        sa.Column("checkpoint_id", sa.Uuid(), nullable=False),
        sa.Column("capture_mode", sa.String(20), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("device_id", sa.Uuid(), nullable=True),
        sa.Column("assignment_id", sa.Uuid(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code_hash"),
        sa.UniqueConstraint("assignment_id"),
        sa.ForeignKeyConstraint(["race_id", "checkpoint_id"], ["checkpoints.race_id", "checkpoints.id"],
                                name="fk_station_pairing_checkpoint", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assignment_id", "race_id", "checkpoint_id", "device_id"],
                                ["device_assignments.id", "device_assignments.race_id",
                                 "device_assignments.checkpoint_id", "device_assignments.device_id"],
                                name="fk_station_pairing_assignment", ondelete="RESTRICT"),
        sa.CheckConstraint("code_hash ~ '^[0-9a-f]{64}$'", name="ck_station_pairing_hash"),
        sa.CheckConstraint("capture_mode IN ('manual', 'camera', 'hybrid')",
                           name="ck_station_pairing_mode"),
        sa.CheckConstraint("expires_at > issued_at", name="ck_station_pairing_expiry"),
        sa.CheckConstraint(
            "(used_at IS NULL AND device_id IS NULL AND assignment_id IS NULL) OR "
            "(used_at IS NOT NULL AND device_id IS NOT NULL AND assignment_id IS NOT NULL)",
            name="ck_station_pairing_used"),
        sa.CheckConstraint("used_at IS NULL OR (used_at >= issued_at AND used_at < expires_at)",
                           name="ck_station_pairing_used_at"),
        sa.CheckConstraint("revoked_at IS NULL OR (used_at IS NULL AND revoked_at >= issued_at)",
                           name="ck_station_pairing_revoked_at"),
    )
    op.create_index("ix_station_pairing_codes_race_id", "station_pairing_codes", ["race_id"])


def downgrade():
    # No permitir pérdida de historial de estaciones.
    connection = op.get_bind()
    count = connection.execute(sa.text(
        "SELECT (SELECT count(*) FROM station_pairing_codes) + "
        "(SELECT count(*) FROM station_installations)"
    )).scalar_one()
    if count:
        raise RuntimeError("La migración contiene historial de vinculación; conserva los datos")
    op.drop_index("ix_station_pairing_codes_race_id", table_name="station_pairing_codes")
    op.drop_table("station_pairing_codes")
    op.drop_table("station_installations")
