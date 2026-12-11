#!/bin/sh
# 口径自检：验证综合否决 / 跟波形坐标两条口径的裁决性质。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -c "
import sys
sys.path.insert(0, '$ROOT')
from harness import policy_check
raise SystemExit(0 if policy_check.check()['ok'] else 1)
"
echo "POLICY_CHECK_PASS"
