"""
ontology.py — Financial fact ontology & normalizer (Layer 1).

Canonical metric IDs + valuation-basis tags + period + source type.

LLM extracts candidate facts → normalizer maps → structured Fact nodes.
Only facts that share (metric_id, valuation_basis, period) are compared.
Different valuation bases ≠ conflict.
"""

from dataclasses import dataclass, field
from hashlib import sha256
from typing import List, Optional, Tuple


# ---------------------------------------------------------------------------
# Canonical metric IDs (stable forever — these are our contract).
# Every extractor (LLM, Docling, XBRL) must map to one of these.
# ---------------------------------------------------------------------------

METRIC_ONTOLOGY = {
    # Balance sheet
    "total_asset":         "Total assets",
    "total_liability":     "Total liabilities",
    "total_equity":        "Total shareholders' equity",
    "total_liability_equity": "Liabilities + equity (balancing item)",

    # Income statement
    "operating_revenue":   "Operating revenue (营业收入)",
    "operating_cost":      "Operating cost (营业成本)",
    "gross_profit":        "Gross profit",
    "net_profit":          "Net profit",
    "net_profit_parent":   "Net profit attributable to parent shareholders",
    "ebitda":              "EBITDA",

    # Cash flow
    "operating_cf_net":    "Operating cash flow net",
    "investing_cf_net":    "Investing cash flow net",
    "financing_cf_net":    "Financing cash flow net",
    "cf_net":              "Net cash flow",
}


# Valuation basis dimensions — each is a closed set of tags.
BASIS_DIMENSIONS = {
    "consolidation": ["consolidated", "parent_only"],
    "recurring":     ["including_non_recurring", "excluding_non_recurring"],
    "restatement":   ["as_reported", "restated"],
    "comparison":    ["period_end", "yoy_change", "qoq_change"],
}

PERIODS = ["annual", "half_year", "q1", "q2", "q3", "q4"]

SOURCE_TRUST = {
    "xbrl":      5,
    "table":     4,
    "footnote":  3,
    "main_text": 2,
    "ocr":       1,
}

TOLERANCE = 0.002  # 0.2% — materially relevant for financial reporting


@dataclass(frozen=True)
class ValuationBasis:
    """Structured valuation-basis tags. Two facts must match ALL tags to compare."""
    consolidation: str = "consolidated"
    recurring: str = "including_non_recurring"
    restatement: str = "as_reported"
    comparison: str = "period_end"

    def key(self) -> str:
        return "|".join([
            f"c={self.consolidation}",
            f"r={self.recurring}",
            f"rs={self.restatement}",
            f"cp={self.comparison}",
        ])


@dataclass(frozen=True)
class SourceRef:
    """Leaf of the DAG — exact location in the original document."""
    document_id: str
    page: int
    bbox: Tuple[float, float, float, float]  # (x0, y0, x1, y1)
    block_id: str
    source_type: str         # "xbrl" | "table" | "main_text" | "footnote" | "ocr"
    footnote_id: Optional[str] = None
    text_snippet: str = ""
    block_hash: str = ""

    @classmethod
    def make(cls, **kwargs) -> "SourceRef":
        # Auto-compute block_hash from text_snippet if not provided.
        kwargs.setdefault("block_hash", sha256(
            kwargs.get("text_snippet", "").encode("utf-8")
        ).hexdigest())
        return cls(**kwargs)


@dataclass(frozen=True)
class Fact:
    """
    A single normalized financial fact — output of the normalizer.

    The 'fact graph' is the set of all Facts that share the same
    (metric_id, basis, period) tuple. That set is what the verification
    engines operate on.
    """
    metric_id: str
    value: float
    unit: str                # "亿元", "万元", "%" ...
    currency: str = "CNY"
    period: str = "annual"
    basis: ValuationBasis = field(default_factory=ValuationBasis)
    source: SourceRef = None

    @property
    def grouping_key(self) -> str:
        """Two facts with the same grouping_key are comparable."""
        return f"{self.metric_id}|{self.basis.key()}|{self.period}"


# ---------------------------------------------------------------------------
# Normalizer — deterministic LLM→Fact mapping.
# The LLM extracts candidate facts as (metric_name, value, context_text).
# The normalizer maps free-form strings → canonical metric_id + basis tags.
# ---------------------------------------------------------------------------

# Heuristic metric name mapping (expand with real training data later).
NAME_TO_METRIC_ID = {
    "营业收入": "operating_revenue",
    "营收": "operating_revenue",
    "revenue": "operating_revenue",
    "operating revenue": "operating_revenue",
    "operating cost": "operating_cost",
    "营业成本": "operating_cost",
    "gross profit": "gross_profit",
    "净利润": "net_profit",
    "net profit": "net_profit",
    "归母净利润": "net_profit_parent",
    "net profit parent": "net_profit_parent",
    "总资产": "total_asset",
    "total assets": "total_asset",
    "总负债": "total_liability",
    "total liabilities": "total_liability",
    "股东权益": "total_equity",
    "shareholders equity": "total_equity",
    "经营性现金流": "operating_cf_net",
    "经营活动产生的现金流量净额": "operating_cf_net",
    "operating cash flow": "operating_cf_net",
    "EBITDA": "ebitda",
}


def normalize(candidate_metric: str,
              value: float,
              source: SourceRef,
              basis: Optional[ValuationBasis] = None,
              unit: str = "亿元",
              period: str = "annual") -> Optional[Fact]:
    """
    Map a free-form LLM-extracted metric name to a canonical Fact.

    Returns None if the metric name cannot be mapped → the candidate fact
    is dropped (LLM hallucinated a metric we don't track).
    """
    key = candidate_metric.strip().lower()
    metric_id = NAME_TO_METRIC_ID.get(key)
    if metric_id is None:
        # Also try title-case / exact match
        metric_id = NAME_TO_METRIC_ID.get(candidate_metric.strip())
    if metric_id is None:
        return None  # Unmappable → drop

    return Fact(
        metric_id=metric_id,
        value=value,
        unit=unit,
        period=period,
        basis=basis or ValuationBasis(),
        source=source,
    )
