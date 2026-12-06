"""
consistency.py — Cross-position numeric consistency engine.

NOT vector similarity. Numeric + accounting-standard checks:
  * Same metric across main_text / table / footnote → must agree within tolerance
  * Later (Day 3+): articulation rules — assets = liabilities + equity, etc.
  * Later (Day 3+): definition-aware ROE (weighted vs diluted), debt (gross vs total)
"""

from dataclasses import dataclass
from typing import List, Optional, Tuple

from ontology import Fact  # Consistency engine works on Facts, not EvidenceBlocks


# Tolerance (absolute). In real code, metric-dependent (e.g. 0.5% of value
# for large numbers, 1% for percentages). Hardcoded here for demo.
TOLERANCE = 0.002  # 0.2% — material for financial reporting


@dataclass
class ConsistencyCheckResult:
    metric: str
    facts: List[Fact]
    consistent: bool
    values: List[float]
    max_diff_pct: float
    flagged_pairs: List[Tuple[int, int, float]]


def compare_sources(metric: str, facts: List[Fact]) -> ConsistencyCheckResult:
    """
    Check whether all normalized Facts for the same metric agree within tolerance.
    Works on Facts (the unified pipeline output), never on EvidenceBlocks directly.
    """
    values = [f.value for f in facts]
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
        facts=facts,
        consistent=len(flagged_pairs) == 0,
        values=values,
        max_diff_pct=round(max_diff_pct, 2),
        flagged_pairs=flagged_pairs,
    )


def format_inconsistency(result: ConsistencyCheckResult) -> Optional[str]:
    if result.consistent or len(result.facts) < 2:
        return None

    lines = [f"⚠️ **Numeric inconsistency** for `{result.metric}`:"]
    for i, fact in enumerate(result.facts):
        s = fact.source
        sid = f"{s.source_type}" if s else "unknown"
        spg = f"p{s.page}" if s else "?"
        fn = f", {s.footnote_id}" if s and s.footnote_id else ""
        lines.append(f"  • {sid} ({spg}{fn}): **{fact.value} {fact.unit}**")
    lines.append(f"Max pairwise difference: **{result.max_diff_pct}%**")
    return "\n".join(lines)
