#!/bin/sh
# 跑口径回归测试（标准库 unittest，免 pytest 依赖）。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PYTHONPATH="$ROOT:$ROOT/backend" python3 -m unittest discover -s tests -p 'test_*.py' -v
