#!/bin/zsh
set -eu
cd "${0:A:h}"
PY="$HOME/Movies/KEDR-Local-Video/ltx-2-mlx/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "Не найдено окружение LTX. Проверьте установку по README."
  exit 1
fi
if [[ ! -f "$HOME/.andxgame/admin.json" ]]; then
  "$PY" setup_admin.py
fi
exec "$PY" server.py --open
