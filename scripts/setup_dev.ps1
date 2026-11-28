# Developer setup on Windows. Creates .venv and installs dependencies.
$ErrorActionPreference = "Stop"
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python scripts\fetch_dependencies.py
Write-Host "Done. Run:  .\.venv\Scripts\python main.py"
