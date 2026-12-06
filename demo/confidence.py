"""
confidence.py — Quantified confidence scoring + honest refusal.

Works on Fact (unified pipeline output), never EvidenceBlocks.
Evidence source hierarchy: xbrl > table > main_text > footnote > ocr.
"""

from dataclasses import dataclass
from typing import List, Optional

from ontology import Fact, SOURCE_TRUST
from mock_data import get_mock_facts


REFUSE_THRESHOLD_SOURCES = 1   # Need ≥1 fact to answer
REFUSE_THRESHOLD_RANK = 2      # Need at least footnote-level quality


@dataclass
class ConfidenceResult:
    metric: str
    evidence_count: int
    agreement_level: float
    top_source_rank: int
    score: float
    score_label: str
    should_refuse: bool
    refusal_reason: Optional[str]


def score(metric_id: str, entity_id: str = "", fiscal_year: Optional[int] = None) -> ConfidenceResult:
    """
    Score confidence for all Facts matching a metric_id (optionally filtered
    to one entity + fiscal period). Facts come from get_mock_facts() in demo;
    in production this is the normalizer output.
    """
    all_facts = get_mock_facts()
    facts = [f for f in all_facts if f.metric_id == metric_id]
    if entity_id:
        facts = [f for f in facts if f.entity_id == entity_id]
    if fiscal_year is not None:
        facts = [f for f in facts if f.fiscal_year == fiscal_year]

    if len(facts) == 0:
        return ConfidenceResult(
            metric=metric_id,
            evidence_count=0, agreement_level=0.0, top_source_rank=0,
            score=0.0, score_label="Weak", should_refuse=True,
            refusal_reason=f"No evidence found for `{metric_id}` in the document.",
        )

    values = [f.value for f in facts]
    mean = sum(values) / len(values)
    agreement = (1.0 if mean == 0
                 else max(0.0, min(1.0, 1.0 - (sum((v - mean) ** 2 for v in values)
                                                  / len(values)) ** 0.5 / mean)))

    top_rank = max(SOURCE_TRUST.get(f.source.source_type if f.source else "ocr", 0)
                   for f in facts)
    rank_norm = top_rank / 5.0
    evidence_norm = min(1.0, len(facts) / 3.0)
    score_val = round(0.45 * agreement + 0.30 * rank_norm + 0.25 * evidence_norm, 3)

    label = ("Strong" if score_val >= 0.75
             else "Moderate" if score_val >= 0.45 else "Weak")

    should_refuse = len(facts) < REFUSE_THRESHOLD_SOURCES or top_rank < REFUSE_THRESHOLD_RANK
    if should_refuse:
        reason = ("No evidence found." if len(facts) < REFUSE_THRESHOLD_SOURCES
                  else f"Only low-quality evidence found (rank {top_rank}).")
    else:
        reason = None

    return ConfidenceResult(
        metric=metric_id,
        evidence_count=len(facts),
        agreement_level=round(agreement, 3),
        top_source_rank=top_rank,
        score=score_val,
        score_label=label,
        should_refuse=should_refuse,
        refusal_reason=reason,
    )
