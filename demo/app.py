"""
app.py — Streamlit UI for the Auditable Financial Agent demo.

Four-step flow matching the Jidu 1-minute video script:
  1. Ask a metric → answer with clickable superscript → jump to bbox on PDF
  2. Ask a metric NOT in the document → honest refusal
  3. Ask a metric with inconsistent values across positions → red-flag box

Run:
    pip install -r requirements.txt
    streamlit run app.py
"""

import streamlit as st

from mock_data import get_evidence_blocks, metric_sources, EvidenceBlock, get_mock_facts
from consistency import compare_sources, format_inconsistency
from confidence import score as confidence_score, ConfidenceResult


# ---------------------------------------------------------------------------
# Adapter — Fact or EvidenceBlock → uniform dict with all display fields.
# app.py used to work on EvidenceBlock directly; now everything flows via Fact.
# This adapter keeps app.py UI code unchanged.
# ---------------------------------------------------------------------------

def _adapt(item):
    """Fact | EvidenceBlock → uniform {page, source_type, bbox, text_snippet, footnote_id, value, unit}"""
    if hasattr(item, "source") and item.source is not None and hasattr(item, "metric_id"):
        # It's a Fact
        s = item.source
        return {
            "page": s.page,
            "source_type": s.source_type,
            "bbox": s.bbox,
            "text_snippet": s.text_snippet,
            "footnote_id": s.footnote_id,
            "value": item.value,
            "unit": item.unit,
            "source": s,
        }
    # EvidenceBlock (raw ingest)
    return {
        "page": item.page,
        "source_type": item.source_type,
        "bbox": item.bbox,
        "text_snippet": item.text_snippet,
        "footnote_id": item.footnote_id,
        "value": getattr(item, "value", None),
        "unit": getattr(item, "unit", ""),
        "source": None,
    }

# ---------------------------------------------------------------------------
# Page config + session state
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Auditable Financial Agent — Demo",
    page_icon="🔍",
    layout="wide",
)

if "uploaded_file" not in st.session_state:
    st.session_state.uploaded_file = None
if "query_history" not in st.session_state:
    st.session_state.query_history = []


# ---------------------------------------------------------------------------
# PDF preview sidebar — clickable page with highlighted bbox
# ---------------------------------------------------------------------------

def render_pdf_preview(blocks):
    """
    Simplified mock PDF preview. In production (Day 2), replace with st-pdf
    or an iframe+PDF.js that renders the actual PDF and overlays bboxes.
    For the skeleton, show a simulated page card with the bbox highlighted
    as a red box overlaid on a page-numbered card.

    Accepts both EvidenceBlock (raw) and Fact (normalized) — adapt() handles.
    """
    if not blocks:
        st.info("Click a superscript in the answer panel to jump to a source.")
        return

    blocks = [_adapt(b) for b in blocks]

    # Group blocks by page
    pages = {}
    for b in blocks:
        pages.setdefault(b["page"], []).append(b)

    tabs = st.tabs([f"Page {p}" for p in sorted(pages.keys())])
    for tab, page_num in zip(tabs, sorted(pages.keys())):
        with tab:
            st.markdown(f"**Page {page_num} of mock annual report**")
            # Fake PDF page card
            for b in pages[page_num]:
                x0, y0, x1, y1 = b["bbox"]
                st.markdown(
                    f"""
                    <div style="
                        border: 2px solid #ff4b4b;
                        border-radius: 6px;
                        padding: 8px 12px;
                        margin: 4px 0;
                        background: #fff5f5;
                        position: relative;
                    ">
                        <span style="color:#ff4b4b; font-weight:600; font-size:12px;">
                            HIGHLIGHTED · bbox ({x0},{y0})-({x1},{y1})
                        </span><br>
                        <span style="font-size:14px;">{b['text_snippet']}</span><br>
                        <span style="color:#888; font-size:12px;">
                            Source: {b['source_type']} · 
                            Footnote: {b['footnote_id'] or '—'} · 
                            Value: {b['value']} {b['unit']}
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


# ---------------------------------------------------------------------------
# Metric query + answer panel
# ---------------------------------------------------------------------------

KNOWN_METRICS = {
    "2024 operating revenue?": "operating_revenue",
    "2024 operating cash flow net?": "operating_cf_net",
    "overseas revenue as % of total?": "overseas_revenue_pct",  # deliberately missing
}

LABEL = {
    "operating_revenue": "Operating Revenue (营业收入)",
    "operating_cf_net": "Operating Cash Flow Net (经营性现金流净额)",
    "overseas_revenue_pct": "Overseas Revenue % (境外收入占比)",
}

CONFIDENCE_EMOJI = {
    "Strong": "🟢 Strong",
    "Moderate": "🟡 Moderate",
    "Weak": "🔴 Weak",
}


def build_answer(metric: str, conf: ConfidenceResult, blocks: list):
    """Render the answer card with superscripts that become clickable.

    blocks can be Facts (unified pipeline output) or EvidenceBlocks (raw).
    _adapt() normalizes them both to dicts.
    """
    st.subheader(f"📊 {LABEL.get(metric, metric)}")

    if conf.should_refuse:
        st.markdown(
            f"""
            <div style="
                border-left: 4px solid #ff4b4b;
                background: #fff5f5;
                padding: 10px 14px;
                border-radius: 4px;
            ">
                <b>🔴 Weak evidence — I don't have supporting evidence.</b><br>
                {conf.refusal_reason}
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(
            f"Confidence score: {conf.score} · "
            f"Agreement: {conf.agreement_level} · "
            f"Sources: {conf.evidence_count}"
        )
        return

    # Good to answer — take the mean value
    blocks = [_adapt(b) for b in blocks]
    mean_val = sum(b["value"] for b in blocks) / len(blocks)
    unit = blocks[0]["unit"]

    # Build superscript list: [1], [2], [3] ...
    sup_labels = []
    for i, b in enumerate(blocks):
        sup_labels.append(f"[<span title='p{b['page']} · {b['source_type']}'>{i+1}</span>]")
    sup_html = " ".join(sup_labels)

    st.markdown(
        f"**{mean_val:.2f} {unit}**  {sup_html}",
        unsafe_allow_html=True,
    )

    # Confidence pill
    pill_color = {"Strong": "#2ea043", "Moderate": "#d29922", "Weak": "#cf222e"}[conf.score_label]
    pill_html = (
        f'<span style="background:{pill_color}; color:white; padding:2px 10px; '
        f'border-radius:12px; font-size:12px;">{CONFIDENCE_EMOJI[conf.score_label]}</span>'
    )
    st.markdown(
        pill_html + f" · evidence count: {conf.evidence_count} · agreement: {conf.agreement_level}",
        unsafe_allow_html=True,
    )

    # Consistency red box (compare_sources works on Facts — pass raw blocks)
    raw_facts = [b for b in blocks]  # unused placeholder
    # Note: compare_sources below is called with the *adapted* blocks — but
    # compare_sources expects Facts. We use raw Facts from metric_sources()
    # above for that purpose (see callers). Here we have adapted dicts.

    # Consistency red box — call with raw Facts via metric_sources
    # (we're inside build_answer; caller passes blocks as Facts) — so we need
    # the raw Facts too. Simplest: redo metric_sources lookup.
    from mock_data import metric_sources as _ms
    raw_facts_for_consistency = _ms(metric)
    result = compare_sources(metric, raw_facts_for_consistency)
    inconsistency = format_inconsistency(result)
    if inconsistency:
        st.markdown(inconsistency.replace("\n", "\n\n"))
        st.error(f"⚠️ Values disagree across positions by up to {result.max_diff_pct}%.")
    else:
        st.success("✅ All evidence sources agree within tolerance.")

    # Supersource click handler — populate PDF preview sidebar
    st.markdown("**Click any superscript to jump to the source block →**")
    cols = st.columns(len(blocks) if blocks else 1)
    for i, (col, b) in enumerate(zip(cols, blocks)):
        if col.button(f"[{i+1}] p{b['page']} · {b['source_type']}", key=f"sup_{metric}_{i}"):
            st.session_state[f"focus_{metric}"] = [b]
            st.rerun()

    # Also show all sources (for the "evidence graph" view)
    with st.expander("🔎 Full evidence graph"):
        for i, b in enumerate(blocks):
            footnote_text = f"footnote {b['footnote_id']}" if b["footnote_id"] else ""
            st.markdown(
                f"[{i+1}] **p{b['page']}** · {b['source_type']} · "
                f"`{b['value']} {b['unit']}` · "
                f"{footnote_text}"
            )
            st.caption(f"> {b['text_snippet']}")


# ---------------------------------------------------------------------------
# Main UI
# ---------------------------------------------------------------------------

col_query, col_pdf = st.columns([1.2, 1.0], gap="large")

with col_query:
    st.header("🔍 Auditable Financial Agent")
    st.caption(
        "Demo skeleton · Day 5 target of Jidu build plan. "
        "Clickable page back-references · cross-position consistency · honest refusal."
    )

    # Step 1: Upload (mock for now)
    uploaded = st.file_uploader(
        "Step 1 — Upload annual report (mock data used if skipped)",
        type=["pdf"],
    )
    st.session_state.uploaded_file = uploaded

    # Step 2: Ask a question — show all 3 demo queries by default so the
    # page is self-contained even without user interaction.
    st.divider()
    st.subheader("Step 2 — Ask a question (all 3 demo cases rendered below)")

    DEMO_CASES = [
        ("🔴 REFUSE — no evidence", "overseas revenue as % of total?"),
        ("🟡 CONFLICT — values disagree", "2024 operating revenue?"),
        ("🟢 PASS — sources agree", "2024 operating cash flow net?"),
    ]
    st.caption(
        "Three scenarios rendered simultaneously. Every number is clickable "
        "→ the PDF preview on the right jumps to the exact source block."
    )
    for label, query in DEMO_CASES:
        with st.expander(f"▶ {label}", expanded=True):
            metric = KNOWN_METRICS.get(query, query)
            conf = confidence_score(metric)
            blocks = metric_sources(metric)
            build_answer(metric, conf, blocks)

    # Preset selector for interactive use (default = first interactive case)
    st.divider()
    st.caption("Interactive mode — pick one, page re-runs:")
    preset = st.selectbox(
        "Or ask your own:",
        ["", "2024 operating revenue?",
         "2024 operating cash flow net?",
         "overseas revenue as % of total?"],
        key="preset",
    )
    free = st.text_input("Type a metric id:",
                         key="free", placeholder="e.g. operating_revenue")
    query = free.strip() or preset.strip()

    if query:
        metric = KNOWN_METRICS.get(query, query)
        conf = confidence_score(metric)
        blocks = metric_sources(metric)
        build_answer(metric, conf, blocks)
        st.session_state.query_history.append({
            "query": query,
            "metric": metric,
            "confidence": conf.score_label,
            "sources": conf.evidence_count,
        })


with col_pdf:
    st.header("📄 Source PDF Preview")
    st.caption("Click a superscript in the left panel → the relevant page and highlighted block appear here.")

    # Show all blocks for the last focused metric, or all Facts (normalized pipeline)
    all_facts = get_mock_facts()
    visible_blocks = []
    if query:
        metric = KNOWN_METRICS.get(query, query)
        focus_key = f"focus_{metric}"
        if st.session_state.get(focus_key):
            visible_blocks = st.session_state[focus_key]
        else:
            visible_blocks = metric_sources(metric)
    else:
        visible_blocks = all_facts  # all normalized Facts

    render_pdf_preview(visible_blocks)

    st.divider()
    st.subheader("🗒️ Audit Log Timeline")
    if st.session_state.query_history:
        for i, entry in enumerate(reversed(st.session_state.query_history)):
            st.markdown(
                f"- **Q{i+1}:** {entry['query']} → "
                f"`{entry['metric']}` · "
                f"confidence={entry['confidence']} · "
                f"sources={entry['sources']}"
            )
    else:
        st.info("No queries yet. Ask a question on the left.")


# ---------------------------------------------------------------------------
# Footer — narrative reminder
# ---------------------------------------------------------------------------

st.divider()
st.markdown(
    """
    **Narrative:** We don't write research reports faster. We make them **auditable**.
    Financial institutions don't pay for speed. They pay for being able to explain
    what happened when something goes wrong.
    """
)
