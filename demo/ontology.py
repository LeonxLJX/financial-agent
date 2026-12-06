"""
ontology.py — Financial fact ontology & normalizer (Layer 1).

Canonical metric IDs + valuation-basis tags + company entity + period +
source type. The single home for all structured financial facts.

Pipeline (this is the ONLY allowed pipeline):
  PDF ingestion → EvidenceBlock (page/bbox/block_hash/entity_id/fiscal_period)
                → CandidateFact (metric_name, value, unit, quote)
                → Fact (normalized metric_id + basis)
                → Rule engine + Consensus
                → Evidence DAG
                → Gatekeeper

All downstream consumers (rule_engine, consistency, confidence, dag,
end_to_end_test) MUST operate on Fact. EvidenceBlock exists only as the
ingest-layer struct before normalization — it is NOT a parallel model.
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
    "total_asset":             "Total assets",
    "total_liability":         "Total liabilities",
    "total_equity":            "Total shareholders' equity",
    "total_liability_equity": "Liabilities + equity (balancing item)",
    "receivable":              "Accounts receivable",
    "inventory":               "Inventory",
    "goodwill":                "Goodwill",
    "other_receivable":        "Other receivables",
    "related_party_payable":   "Related-party payables",

    # Income statement
    "operating_revenue":       "Operating revenue (营业收入)",
    "operating_cost":          "Operating cost (营业成本)",
    "gross_profit":            "Gross profit",
    "selling_expense":         "Selling expenses",
    "admin_expense":           "Administrative expenses",
    "research_expense":        "R&D expenses",
    "net_profit":              "Net profit",
    "net_profit_parent":       "Net profit attributable to parent shareholders",
    "ebitda":                  "EBITDA",

    # Cash flow
    "operating_cf_net":        "Operating cash flow net",
    "investing_cf_net":        "Investing cash flow net",
    "financing_cf_net":        "Financing cash flow net",
    "cf_net":                  "Net cash flow",

    # Derived / ratio (computed in rule_engine, not extracted)
    "gross_margin":            "Gross margin (%)",
    "roa":                     "ROA (%)",
    "roe":                     "ROE (%)",
    "debt_ratio":              "Liabilities / Assets",
    "goodwill_to_equity":      "Goodwill / Equity (%)",
    "receivable_to_revenue":   "Receivable growth / Revenue growth",
}


# Valuation basis dimensions — each is a closed set of tags.
BASIS_DIMENSIONS = {
    "consolidation": ["consolidated", "parent_only"],
    "recurring":     ["including_non_recurring", "excluding_non_recurring"],
    "restatement":   ["as_reported", "restated"],
    "comparison":    ["period_end", "yoy_change", "qoq_change"],
}

FISCAL_PERIODS = ["FY", "H1", "Q1", "Q2", "Q3", "Q4"]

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


# ---------------------------------------------------------------------------
# EvidenceBlock — ingestion-layer struct. Produced by PDF parsing.
# This is the ONE structure pre-normalization. No other "parallel" models exist.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EvidenceBlock:
    """
    Single block extracted from a source document (PDF / XBRL / OCR).

    This is the raw ingest output. It carries entity_id + fiscal dimensions
    so PIT / cross-company / restatement detection can work.

    Consumed by extractors → CandidateFact → normalizer → Fact.
    """
    # Source location (identical to SourceRef fields but lives here too
    # because EvidenceBlock doesn't yet have a SourceRef — SourceRef is built
    # when we go into Fact)
    document_id: str
    page: int
    bbox: Tuple[float, float, float, float]  # (x0, y0, x1, y1)
    block_id: str
    source_type: str                       # "xbrl" | "table" | "main_text" | "footnote" | "ocr"
    footnote_id: Optional[str] = None
    text_snippet: str = ""
    block_hash: str = ""

    # Company + fiscal dimensions (P0-2 addition)
    entity_id: str = ""                    # "600519.SH" or unified social credit code
    fiscal_year: Optional[int] = None      # accounting year, NOT calendar year
    fiscal_period: str = "FY"              # "FY" | "H1" | "Q1"..."Q4"
    report_date: Optional[str] = None      # filing date "YYYY-MM-DD" — PIT critical

    # Normalization hint — pre-normalized metric name for the normalizer.
    # Extractors (LLM, rules) fill this; raw PDF ingesters may leave it blank.
    metric_name_hint: str = ""

    @classmethod
    def make(cls, **kwargs) -> "EvidenceBlock":
        kwargs.setdefault("block_hash", sha256(
            kwargs.get("text_snippet", "").encode("utf-8")
        ).hexdigest())
        return cls(**kwargs)

    def to_source_ref(self) -> "SourceRef":
        """EvidenceBlock → SourceRef (used when building Fact)."""
        return SourceRef(
            document_id=self.document_id,
            page=self.page,
            bbox=self.bbox,
            block_id=self.block_id,
            source_type=self.source_type,
            footnote_id=self.footnote_id,
            text_snippet=self.text_snippet,
            block_hash=self.block_hash,
        )


# ---------------------------------------------------------------------------
# SourceRef — pointer back to a document block (leaf of the DAG).
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SourceRef:
    """Leaf of the DAG — exact location in the original document."""
    document_id: str
    page: int
    bbox: Tuple[float, float, float, float]
    block_id: str
    source_type: str
    footnote_id: Optional[str] = None
    text_snippet: str = ""
    block_hash: str = ""

    @classmethod
    def make(cls, **kwargs) -> "SourceRef":
        kwargs.setdefault("block_hash", sha256(
            kwargs.get("text_snippet", "").encode("utf-8")
        ).hexdigest())
        return cls(**kwargs)


# ---------------------------------------------------------------------------
# Fact — output of the normalizer. The single model the entire engine uses.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Fact:
    """
    A single normalized financial fact. The fact graph is the set of all
    Facts that share (metric_id, basis, entity_id, fiscal_year, fiscal_period).
    """
    metric_id: str
    value: float
    unit: str                           # "亿元", "万元", "%" ...
    currency: str = "CNY"
    basis: ValuationBasis = field(default_factory=ValuationBasis)
    source: Optional[SourceRef] = None

    # P0-2 additions: company + fiscal
    entity_id: str = ""
    fiscal_year: Optional[int] = None
    fiscal_period: str = "FY"            # "FY" | "H1" | "Q1"..."Q4"
    report_date: Optional[str] = None    # PIT alignment

    @property
    def grouping_key(self) -> str:
        """Two facts with the same grouping_key are comparable."""
        return (
            f"{self.entity_id}|{self.metric_id}|{self.basis.key()}|"
            f"FY{self.fiscal_year}|{self.fiscal_period}"
        )

    def summary(self) -> str:
        return (
            f"[{self.entity_id} {self.fiscal_year}/{self.fiscal_period}] "
            f"{self.metric_id}={self.value} {self.unit} · "
            f"basis={self.basis.key()}"
        )


# ---------------------------------------------------------------------------
# Normalizer — deterministic CandidateFact → Fact mapping (Layer 1).
# ---------------------------------------------------------------------------

NAME_TO_METRIC_ID = {
    # Chinese (A-share annual reports)
    "营业收入": "operating_revenue", "营收": "operating_revenue",
    "营业成本": "operating_cost",
    "毛利润": "gross_profit", "毛利": "gross_profit",
    "净利润": "net_profit",
    "归母净利润": "net_profit_parent",
    "总资产": "total_asset",
    "总负债": "total_liability",
    "股东权益": "total_equity",
    "经营性现金流": "operating_cf_net",
    "经营活动产生的现金流量净额": "operating_cf_net",
    "投资活动产生的现金流量净额": "investing_cf_net",
    "筹资活动产生的现金流量净额": "financing_cf_net",
    "商誉": "goodwill",
    "应收账款": "receivable",
    "存货": "inventory",
    "销售费用": "selling_expense",
    "管理费用": "admin_expense",
    "研发费用": "research_expense",
    "审计意见": "audit_opinion",
    "关联交易": "related_party_transaction",

    # English
    "revenue": "operating_revenue", "operating revenue": "operating_revenue",
    "operating cost": "operating_cost",
    "gross profit": "gross_profit",
    "net profit": "net_profit",
    "net profit parent": "net_profit_parent",
    "total assets": "total_asset",
    "total liabilities": "total_liability",
    "shareholders equity": "total_equity",
    "operating cash flow": "operating_cf_net",
    "investing cash flow": "investing_cf_net",
    "financing cash flow": "financing_cf_net",
    "EBITDA": "ebitda",
}


def normalize(candidate_metric: str,
              value: float,
              source: SourceRef,
              basis: Optional[ValuationBasis] = None,
              unit: str = "亿元",
              entity_id: str = "",
              fiscal_year: Optional[int] = None,
              fiscal_period: str = "FY",
              report_date: Optional[str] = None) -> Optional[Fact]:
    """
    Map a free-form LLM-extracted metric name to a canonical Fact.

    Returns None if the metric name cannot be mapped — the candidate
    is dropped (unmappable hallucination).
    """
    key = candidate_metric.strip().lower()

    # 1. Already a canonical metric_id (e.g. "operating_revenue") — use directly
    if key in METRIC_ONTOLOGY:
        metric_id = key
    # 2. Heuristic mapping (Chinese free text, English free text)
    else:
        metric_id = NAME_TO_METRIC_ID.get(key) or NAME_TO_METRIC_ID.get(candidate_metric.strip())

    if metric_id is None:
        return None

    return Fact(
        metric_id=metric_id,
        value=value,
        unit=unit,
        basis=basis or ValuationBasis(),
        source=source,
        entity_id=entity_id,
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        report_date=report_date,
    )
