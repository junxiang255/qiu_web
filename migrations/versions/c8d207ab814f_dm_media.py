"""Private message attachments."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import MEDIUMBLOB

revision = 'c8d207ab814f'
down_revision = 'b3785f9adc31'
branch_labels = depends_on = None


def upgrade():
    op.create_table('direct_media',
        sa.Column('message_id', sa.Integer(), sa.ForeignKey('direct_message.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('sticker', sa.String(128)),
        sa.Column('data', sa.LargeBinary().with_variant(MEDIUMBLOB(), 'mysql')),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('width', sa.Integer(), nullable=False),
        sa.Column('height', sa.Integer(), nullable=False))


def downgrade():
    if op.get_bind().scalar(sa.text('SELECT 1 FROM direct_media LIMIT 1')):
        raise RuntimeError('Preserve existing attachments before downgrade')
    op.drop_table('direct_media')
