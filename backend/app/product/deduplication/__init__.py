from app.product.deduplication.artifacts import (
    ArtifactDeduplicator,
)
from app.product.deduplication.deadlines import (
    DeadlineDeduplicator,
)
from app.product.deduplication.requirements import (
    RequirementDeduplicator,
)


__all__ = [
    "ArtifactDeduplicator",
    "DeadlineDeduplicator",
    "RequirementDeduplicator",
]