"""El beneficiario tiene su sesión abierta en un solo teléfono a la vez

`users.session_id`: la sesión vigente del beneficiario (PACIENTE). Cada vez que ingresa se genera una nueva y la
sesión que tuviera abierta en otro teléfono deja de valer. Las cuentas del personal no la usan.

Revision ID: 20261208_000001
Revises: 20261125_000001
Create Date: 2026-12-08

"""
from alembic import op
import sqlalchemy as sa

revision = "20261208_000001"
down_revision = "20261125_000001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("session_id", sa.String(36), nullable=True))


def downgrade():
    op.drop_column("users", "session_id")
