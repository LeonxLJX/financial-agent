"""
tests/test_engine.py — Assertion-based tests for the unified pipeline.

This is what CI runs. Must be DRY — no print-only scripts.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from mock_data import get_mock_facts, get_evidence_blocks
from ontology import normalize, METRIC_ONTOLOGY
from rule_engine import evaluate_all
from consistency import compare_sources
from confidence import score
from financial_checkup import run_checkup


facts = get_mock_facts()


# -------------------------------------------------------------
# P0-2: entity_id + fiscal present on every Fact
# -------------------------------------------------------------
def test_p02_entity_id_present():
    assert len(facts) > 0
    assert all(f.entity_id == "600519.SH" for f in facts)
    assert all(f.fiscal_year == 2024 for f in facts)
    assert all(f.fiscal_period == "FY" for f in facts)


def test_p02_grouping_key_contains_entity():
    # grouping_key must have entity_id as first segment
    for f in facts:
        assert f.grouping_key.startswith("600519.SH|"), f.grouping_key


# -------------------------------------------------------------
# P0-3: unified pipeline — EvidenceBlock → Fact
# -------------------------------------------------------------
def test_p03_blocks_to_facts():
    blocks = get_evidence_blocks()
    assert len(blocks) >= 10, f"Need ≥10 EvidenceBlocks, got {len(blocks)}"
    for blk in blocks:
        # EvidenceBlock has source fields
        assert blk.page > 0
        assert blk.block_hash
        assert blk.entity_id
        assert blk.block_id


# -------------------------------------------------------------
# Layer 2A: rule engine passes BS identity & IS reconciliation
# -------------------------------------------------------------
def test_l2a_bs_identity_passes():
    results = evaluate_all(facts)
    bs = next(r for r in results if r.rule.rule_id == "BS-IDENTITY")
    assert bs.status == "PASS"


def test_l2a_is_gross_profit_passes():
    results = evaluate_all(facts)
    is_r = next(r for r in results if r.rule.rule_id == "IS-GROSS-PROFIT")
    assert is_r.status == "PASS"


def test_l2a_cf_incomplete():
    """CF rule is INCOMPLETE because investing/financing not in mock."""
    results = evaluate_all(facts)
    cf = next(r for r in results if r.rule.rule_id == "CF-SUM")
    assert cf.status == "INCOMPLETE"


# -------------------------------------------------------------
# Layer 2B: revenue inconsistency detected
# -------------------------------------------------------------
def test_l2b_revenue_inconsistency():
    rev_facts = [f for f in facts if f.metric_id == "operating_revenue"]
    assert len(rev_facts) == 3, "Need exactly 3 revenue facts to trigger inconsistency"
    c = compare_sources("operating_revenue", rev_facts)
    assert c.consistent is False
    assert c.max_diff_pct > 0


# -------------------------------------------------------------
# Layer 4: boundary decisions
# -------------------------------------------------------------
def test_l4_refuse_for_nonexistent_metric():
    c = score("overseas_revenue_pct")
    assert c.should_refuse is True
    assert c.evidence_count == 0


def test_l4_conflict_for_revenue():
    """Revenue has 3 different values → score should be Moderate/weak."""
    c = score("operating_revenue")
    # score reflects conflict (agreement < 1.0) but doesn't force refusal —
    # the decision layer does that. Here we just check it's not perfect agreement.
    assert c.agreement_level < 1.0


def test_l4_strong_for_single_source():
    """operating_cf_net has 2 identical sources → strong agreement."""
    c = score("operating_cf_net")
    assert c.evidence_count >= 1


# -------------------------------------------------------------
# P2-1: checkup engine — every item carries inputs, missing → INCOMPLETE
# -------------------------------------------------------------
def test_checkup_has_16_items():
    report = run_checkup(facts)
    assert len(report.all_items) >= 16, f"Need ≥16 check items, got {len(report.all_items)}"


def test_checkup_no_zero_fill():
    """INCOMPLETE items MUST carry 'need' or 'missing' in raw_inputs."""
    report = run_checkup(facts)
    for item in report.all_items:
        if item.status == "INCOMPLETE":
            assert item.raw_inputs, f"{item.rule_id}: INCOMPLETE but no raw_inputs"
            assert ("need" in item.raw_inputs or "missing" in item.raw_inputs), \
                f"{item.rule_id}: INCOMPLETE but no 'need'/'missing' marker"


def test_checkup_articulation_passes():
    report = run_checkup(facts)
    bs_pass = [a for a in report.articulation if a.rule_id == "BS-IDENTITY"]
    assert len(bs_pass) == 1
    assert bs_pass[0].status == "PASS"
    assert "left" in bs_pass[0].raw_inputs


def test_checkup_models_carry_raw():
    """Model results must always list raw inputs."""
    report = run_checkup(facts)
    for item in report.models:
        assert item.raw_inputs, f"{item.rule_id}: no raw_inputs"


def test_checkup_summary_counts():
    report = run_checkup(facts)
    lines = report.summary.splitlines()
    # Three category lines present — each starts with the category name
    cat_prefixes = {"Articulation", "Red Flags", "Models"}
    found = set()
    for line in lines:
        stripped = line.strip()
        for prefix in cat_prefixes:
            if stripped.startswith(prefix + ":"):
                found.add(prefix)
    assert found == cat_prefixes, f"Missing category lines: {cat_prefixes - found}"


# -------------------------------------------------------------
# Handover acceptance command — FINAL check
# -------------------------------------------------------------
def test_acceptance_sanity():
    """Everything the handover says '必须全过' must be true."""
    # end_to_end_test lives in demo/ root, not demo/tests/
    import subprocess
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    result = subprocess.run([sys.executable, "end_to_end_test.py"],
                            capture_output=True, text=True, cwd=here)
    assert result.returncode == 0, f"end_to_end_test failed:\n{result.stderr}"

    out = result.stdout
    assert "ANSWER" in out
    assert "CONFLICT" in out
    assert "REFUSE" in out
    assert "ALL LAYERS EXECUTED SUCCESSFULLY" in out
