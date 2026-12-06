"""
confidence.py — Quantified confidence scoring + honest refusal.

Evidence source hierarchy (higher = more trustworthy):
  xbrl  >  table  >  main_text  >  footnote  >  ocr
"""

from dataclasses import dataclass
from typing import List, Optional

from mock_data import EvidenceBlock, metric_sources

SOURCE_RANK = {
    "xbrl": 5,
    "table": 4,
    "main_text": 3,
    "footnote": 2,
    "ocr": 1,
}

REFUSE_THRESHOLD_SOURCES = 1   # Need ≥1 evidence block to answer
REFUSE_THRESHOLD_RANK = 2      # Need at least footnote-level quality


@dataclass
class ConfidenceResult:
    metric: str
    evidence_count: int
    agreement_level: float          # 0–1: how well sources agree (1.0 = perfect)
    top_source_rank: int
    score: float                    # 0–1 overall
    score_label: str                # "Strong" | "Moderate" | "Weak"
    should_refuse: bool
    refusal_reason: Optional[str]


def score(metric: str) -> ConfidenceResult:
    blocks = metric_sources(metric)

    if len(blocks) == 0:
        return ConfidenceResult(
            metric=metric,
            evidence_count=0,
            agreement_level=0.0,
            top_source_rank=0,
            score=0.0,
            score_label="Weak",
            should_refuse=True,
            refusal_reason=f"No evidence found for `{metric}` in the document.",
        )

    # Agreement: 1 - (std / mean), clamped to [0, 1]
    values = [b.value for b in blocks]
    mean = sum(values) / len(values)
    if mean == 0:
        agreement = 1.0
    else:
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        agreement = max(0.0, min(1.0, 1.0 - (variance ** 0.5) / mean))

    top_rank = max(SOURCE_RANK.get(b.source_type, 0) for b in blocks)
    rank_norm = top_rank / 5.0  # 0–1

    evidence_norm = min(1.0, len(blocks) / 3.0)  # Diminishing returns after 3 sources

    score = round(0.45 * agreement + 0.30 * rank_norm + 0.25 * evidence_norm, 3)

    if score >= 0.75:
        label = "Strong"
    elif score >= 0.45:
        label = "Moderate"
    else:
        label = "Weak"

    should_refuse = (
        len(blocks) < REFUSE_THRESHOLD_SOURCES
        or top_rank < REFUSE_THRESHOLD_RANK
    )

    refusal_reason = None
    if should_refuse:
        if len(blocks) < REFUSE_THRESHOLD_SOURCES:
            refusal_reason = f"No evidence found for `{metric}`."
        else:
            refusal_reason = (
                f"Only low-quality evidence found (rank {top_rank}). "
                f"Cannot reliably confirm `{metric}`."
            )

    return ConfidenceResult(
        metric=metric,
        evidence_count=len(blocks),
        agreement_level=round(agreement, 3),
        top_source_rank=top_rank,
        score=score,
        score_label=label,
        should_refuse=should_refuse,
        refusal_reason=refusal_reason,
    )
