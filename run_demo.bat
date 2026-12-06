@echo off
REM One-click run for local testing. Codespaces (devcontainer) mounts this repo
REM and `pip install -r requirements.txt` already ran as postCreateCommand,
REM so this just starts Streamlit on 0.0.0.0:8501.
cd demo
streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true
