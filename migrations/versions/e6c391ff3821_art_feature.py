"""Art gallery selection and one-time author reward."""
from alembic import op
import sqlalchemy as sa

revision = "e6c391ff3821"
down_revision = "0a4569615c1b"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE artwork ADD COLUMN featured BOOLEAN NOT NULL DEFAULT 0, "
               "ADD COLUMN feature_rewarded BOOLEAN NOT NULL DEFAULT 0, "
               "ALGORITHM=INPLACE, LOCK=NONE")


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM artwork WHERE featured OR feature_rewarded")):
        raise RuntimeError("Preserve awarded artworks before removing the reward history")
    op.execute("ALTER TABLE artwork DROP COLUMN featured, DROP COLUMN feature_rewarded")

