"""Bilibili account links."""
from alembic import op
import sqlalchemy as sa

revision = "849de526c002"
down_revision = "ab5740e6da72"
branch_labels = depends_on = None


def upgrade():
    op.create_table("bili_link",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("identity", sa.String(64), nullable=False, unique=True),
        sa.Column("nickname", sa.String(80), nullable=False),
        mysql_charset="utf8mb4")


def downgrade():
    op.drop_table("bili_link")
