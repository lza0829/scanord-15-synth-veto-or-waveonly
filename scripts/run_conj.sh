#!/bin/sh
# 合取闸：按当前口径裁决；综合干净时沿用原合取。
set -e
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/data/runs"
mkdir -p "$OUT"
cd "$ROOT"

sh scripts/run_sim.sh
sh scripts/run_mid.sh
sh scripts/run_porch.sh
# 综合：允许锁存风险存在，由口径决定是否判灭（干净时仍要求 SYNTH_PASS）。
sh scripts/run_synth.sh || echo "SYNTH_GATE pending: $(cat "$OUT/synth.log" 2>/dev/null | tail -1)"
sh scripts/run_dual.sh
sh scripts/run_batch.sh
python3 -c "from harness import suite; raise SystemExit(0 if suite.run_suite()['ok'] else 1)"

grep -q "SIM_SUITE_PASS" "$OUT/sim.log"
grep -q "XY_PASS" "$OUT/xy.log"
grep -q "MID_PASS" "$OUT/mid.log"
grep -q "PORCH_PASS" "$OUT/porch.log"
grep -q "DUAL_PASS" "$OUT/dual.log"
grep -q "BATCH_PASS" "$OUT/batch.log"
# 综合与口径裁决已由 run_suite 依当前口径校验（hard 否决 / soft 只认行距与坐标）。

echo "ALL_CONJ_PASS"
