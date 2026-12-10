"""Pure Semantic Similarity Rating (SSR) core without LLM coupling."""

from ssr_ec.ssr.anchors import PURCHASE_INTENT_ANCHORS, AnchorSet
from ssr_ec.ssr.engine import SSREngine, similarities_to_probs
from ssr_ec.ssr.validation import ValidationReport, validate_across_segments, validate_distribution

__all__ = [
    "AnchorSet",
    "PURCHASE_INTENT_ANCHORS",
    "SSREngine",
    "ValidationReport",
    "similarities_to_probs",
    "validate_across_segments",
    "validate_distribution",
]
