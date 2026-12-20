@echo off
cd /d "%~dp0"
python -c "import fastapi, uvicorn, tldextract, trafilatura, keyring, pandas, openpyxl, sqlalchemy" || python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
if not exist frontend\dist\index.html (
  pushd frontend
  call npm.cmd ci --no-audit --no-fund && call npm.cmd run build
  if errorlevel 1 exit /b 1
  popd
)
if /I not "%OFFLINE%"=="true" docker compose up -d searxng
echo Open http://127.0.0.1:8501
python serve.py
