# Streamlit Demo — Auditable Financial Agent (Skeleton)

This directory contains a **runnable skeleton** demonstrating the three core differentiators:

1. Clickable page-level back-references
2. Cross-position numeric consistency checking (flags mismatches in red)
3. Honest refusal + quantified confidence scoring

**It runs out of the box with mock data.** Swap in `docling` / `sec-parser` on Day 1 of the 5-day plan.

## Run

```bash
pip install -r requirements.txt
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## Demo Script (matches Jidu 1-minute video)

| Step | What Happens | Which Feature It Shows |
|---|---|---|
| 1 | Upload a mock annual report → ask "2024 operating cash flow?" → answer with superscript `[7]` → click it → PDF preview jumps to page 47, highlights bbox | Page-level clickable back-reference |
| 2 | Ask "overseas revenue %?" → Agent says "Weak evidence — not separately disclosed. Cannot confirm." | Honest refusal |
| 3 | Ask "2024 revenue?" → answer shows `⚠️ Inconsistency: main text 12.3B / table 12.28B / footnote 12.31B` | Cross-position numeric consistency |

## Architecture

```
app.py          ← Streamlit UI (4-step demo flow)
mock_data.py    ← Fake annual report content + fake metric values (intentional mismatches built in)
consistency.py  ← Numeric consistency engine — detects same metric across 3 positions, flags mismatch
confidence.py   ← Evidence hierarchy + forced refusal logic
```

## Where Real Components Swap In

| Skeleton File | Swap With (Day 1 of Plan) |
|---|---|
| `mock_data.py` → `get_evidence_blocks()` | Docling parser output: `docling.document_converter.DocumentConverter().convert(pdf_path).document` |
| `consistency.py` → `compare_sources()` | Add rule library: weighted vs diluted ROE, gross vs total debt, articulation checks |
| `confidence.py` → `refuse_if_no_evidence()` | Add A-share XBRL feed (a-stock-data MCP) as structured evidence tier |
