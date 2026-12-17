"""FFmpeg post-production, animated ASS captions, and thumbnail generation."""

from voxelriot.production.captions import generate_ass_captions
from voxelriot.production.post_producer import PostProducer, PostProductionResult
from voxelriot.production.thumbnails import ThumbnailGenerator

__all__ = [
    "PostProducer",
    "PostProductionResult",
    "ThumbnailGenerator",
    "generate_ass_captions",
]
