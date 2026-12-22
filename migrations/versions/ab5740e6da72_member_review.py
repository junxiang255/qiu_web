"""One rating per reviewer and member."""
from alembic import op
import sqlalchemy as sa

revision = "ab5740e6da72"
down_revision = "d6bc921fa034"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "member_review",
        sa.Column("target_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("author_id", sa.Integer(), sa.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("stars", sa.Integer(), nullable=False),
        sa.Column("note", sa.String(200), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        mysql_charset="utf8mb4",
    )


def downgrade():
    op.drop_table("member_review")
