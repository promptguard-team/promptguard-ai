"""add the classifier_error action (fail-closed classifier outages)

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # On SQLite the enum is a plain VARCHAR sized to its longest label;
    # 'classifier_error' is no longer than 'blocked_response', so only
    # PostgreSQL's enum type needs the new value.
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TYPE auditaction ADD VALUE IF NOT EXISTS 'classifier_error'")


def downgrade() -> None:
    # PostgreSQL cannot remove a value from an enum type once added, so
    # 'classifier_error' stays in auditaction after this downgrade. Any rows
    # using it must be migrated to another action before downgrading.
    pass
