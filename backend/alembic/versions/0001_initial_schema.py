"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-24 11:03:17.498979
"""
from alembic import op
import sqlalchemy as sa


revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('categories',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('name', sa.String(length=50), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('videos',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('original_filename', sa.String(length=255), nullable=False),
    sa.Column('filename', sa.String(length=64), nullable=True),
    sa.Column('storage_path', sa.String(length=255), nullable=True),
    sa.Column('mime_type', sa.String(length=100), nullable=False),
    sa.Column('file_size', sa.BigInteger(), nullable=False),
    sa.Column('kind', sa.String(length=16), nullable=False),
    sa.Column('duration', sa.Float(), nullable=True),
    sa.Column('nominal_fps', sa.String(length=32), nullable=True),
    sa.Column('average_fps', sa.Float(), nullable=True),
    sa.Column('time_base', sa.String(length=32), nullable=True),
    sa.Column('frame_rate_mode', sa.String(length=8), nullable=True),
    sa.Column('min_frame_gap_ms', sa.Float(), nullable=True),
    sa.Column('max_frame_gap_ms', sa.Float(), nullable=True),
    sa.Column('width', sa.Integer(), nullable=True),
    sa.Column('height', sa.Integer(), nullable=True),
    sa.Column('total_frames', sa.Integer(), nullable=False),
    sa.Column('processing_status', sa.String(length=16), nullable=False),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("kind IN ('upload','test_cfr','test_vfr','demo')", name='ck_videos_kind'),
    sa.CheckConstraint("processing_status IN ('processing','ready','failed')", name='ck_videos_status'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('frames',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('video_id', sa.BigInteger(), nullable=False),
    sa.Column('frame_index', sa.Integer(), nullable=False),
    sa.Column('pts', sa.BigInteger(), nullable=False),
    sa.Column('timestamp_seconds', sa.Float(), nullable=False),
    sa.Column('width', sa.Integer(), nullable=False),
    sa.Column('height', sa.Integer(), nullable=False),
    sa.Column('frame_path', sa.String(length=255), nullable=False),
    sa.Column('checksum', sa.String(length=64), nullable=False),
    sa.CheckConstraint('frame_index >= 0', name='ck_frames_index_nonnegative'),
    sa.ForeignKeyConstraint(['video_id'], ['videos.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('video_id', 'frame_index', name='uq_frames_video_frame')
    )
    op.create_table('annotations',
    sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
    sa.Column('video_id', sa.BigInteger(), nullable=False),
    sa.Column('frame_index', sa.Integer(), nullable=False),
    sa.Column('category_id', sa.Integer(), nullable=False),
    sa.Column('x', sa.Float(), nullable=False),
    sa.Column('y', sa.Float(), nullable=False),
    sa.Column('width', sa.Float(), nullable=False),
    sa.Column('height', sa.Float(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('width > 0 AND height > 0', name='ck_annotations_size_positive'),
    sa.CheckConstraint('x >= 0 AND y >= 0', name='ck_annotations_origin_nonnegative'),
    sa.ForeignKeyConstraint(['category_id'], ['categories.id'], ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['video_id', 'frame_index'], ['frames.video_id', 'frames.frame_index'], name='fk_annotations_frame', ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_annotations_video_frame', 'annotations', ['video_id', 'frame_index'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_annotations_video_frame', table_name='annotations')
    op.drop_table('annotations')
    op.drop_table('frames')
    op.drop_table('videos')
    op.drop_table('categories')
