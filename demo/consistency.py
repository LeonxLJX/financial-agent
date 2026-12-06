"""
consistency.py — Cross-position numeric consistency engine.

NOT vector similarity. Numeric + accounting-standard checks:
  * Same metric across main_text / table / footnote → must agree within tolerance
  * Later (Day 3+): articulation rules — assets = liabilities + equity, etc.
  * Later (Day 3+): definition-aware ROE (weighted vs diluted), debt (gross vs total)
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple

from mock_data import EvidenceBlock


# Tolerance (absolute). In real code, metric-dependent (e.g. 0.5% of value
# for large numbers, 1% for percentages). Hardcoded here for demo.
TOLERANCE = 0.002  # 0.2% — material for financial reporting


@dataclass
class ConsistencyCheckResult:
    metric: str
    sources: List[EvidenceBlock]
    consistent: bool
    values: List[float]
    max_diff_pct: float          # Largest pairwise difference as % of mean
    flagged_pairs: List[Tuple[int, int, float]]  # (idx_a, idx_b, diff_pct)


def compare_sources(metric: str, blocks: List[EvidenceBlock]) -> ConsistencyCheckResult:
    """
    Check whether all evidence blocks for the same metric agree within tolerance.
    """
    values = [b.value for b in blocks]
    mean_val = sum(values) / len(values) if values else 0.0

    flagged_pairs = []
    max_diff_pct = 0.0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            diff = abs(values[i] - values[j])
            diff_pct = (diff / mean_val * 100.0) if mean_val > 0 else 0.0
            if diff_pct > max_diff_pct:
                max_diff_pct = diff_pct
            if diff_pct > TOLERANCE * 100:
                flagged_pairs.append((i, j, round(diff_pct, 2)))

    return ConsistencyCheckResult(
        metric=metric,
        sources=blocks,
        consistent=len(flagged_pairs) == 0,
        values=values,
        max_diff_pct=round(max_diff_pct, 2),
        flagged_pairs=flagged_pairs,
    )


def format_inconsistency(result: ConsistencyCheckResult) -> Optional[str]:
    """
    Render a human-readable inconsistency warning (the red box in the UI).
    Returns None if consistent.
    """
    if result.consistent or len(result.sources) < 2:
        return None

    lines = [f"⚠️ **Numeric inconsistency** for `{result.metric}`:"]
    for i, block in enumerate(result.sources):
        lines.append(
            f"  • {block.source_type} (p{block.page}, {block.footnote_id or '—'}): "
            f"**{block.value} {block.unit}**"
        )
    lines.append(f"Max pairwise difference: **{result.max_diff_pct}%**")
    return "\n".join(lines)
