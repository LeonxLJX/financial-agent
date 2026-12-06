#!/usr/bin/env bash
# One-click run for Codespaces / Linux.
cd demo && streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true
