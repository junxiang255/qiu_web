"""One-to-one conversations and user-owned blocks."""
from alembic import op
import sqlalchemy as sa

revision = 'b3785f9adc31'
down_revision = 'e6c391ff3821'
branch_labels = depends_on = None


def member(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)


def upgrade():
    op.create_table('direct_message',
        sa.Column('id', sa.Integer(), primary_key=True),
        member('sender'), member('recipient'),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created', sa.DateTime(), nullable=False),
        sa.Column('seen', sa.Boolean(), nullable=False),
        sa.Index('dm_pair', 'sender', 'recipient', 'id'),
        sa.Index('dm_inbox', 'recipient', 'seen', 'sender'),
        sa.Index('dm_recent', 'sender', 'created'))
    op.create_table('direct_block', member('owner'), member('peer'),
        sa.PrimaryKeyConstraint('owner', 'peer'), sa.Index('dm_block_peer', 'peer'))


def downgrade():
    for table in ('direct_message', 'direct_block'):
        if op.get_bind().scalar(sa.text('SELECT 1 FROM ' + table + ' LIMIT 1')):
            raise RuntimeError('Back up private conversations and blocks before removing these tables')
    op.drop_table('direct_block')
    op.drop_table('direct_message')
