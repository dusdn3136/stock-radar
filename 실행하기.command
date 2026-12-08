#!/bin/bash
# 더블클릭하면 실행돼요. 처음 한 번은 설치 때문에 1~2분 걸려요.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv || { echo "python3가 필요해요."; read; exit 1; }
  .venv/bin/pip install -q --upgrade pip
  .venv/bin/pip install -q -r requirements.txt
fi
[ -f .env ] || cp .env.example .env
.venv/bin/streamlit run app.py --server.headless false
