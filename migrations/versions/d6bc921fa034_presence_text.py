"""Optional label shown only while a member is online."""
from alembic import op
import sqlalchemy as sa

revision = "d6bc921fa034"
down_revision = "c8d207ab814f"
branch_labels = depends_on = None


def upgrade():
    op.add_column("user", sa.Column("presence_text", sa.String(5), nullable=True))


def downgrade():
    op.drop_column("user", "presence_text")
