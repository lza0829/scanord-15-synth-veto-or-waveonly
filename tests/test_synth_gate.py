# -*- coding: utf-8 -*-
"""综合净室裁决口径回归测试。

覆盖：
- 同一风险样本两条口径通关状态相反
- 重风险组口径一以贯之
- 正向对照两口径一致亮绿、负对照一致判灭
- 邻路干净会话不被改写
- 三态（行距/坐标/通关）按口径自洽
- 翻到对面后风险样本状态互换
- 冷启动（新进程）仍锚定同一口径
- API /api/suite、/api/policy 端到端
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from harness import policy_check, synth_gate  # noqa: E402


class PolicyRulesTest(unittest.TestCase):
    def setUp(self) -> None:
        synth_gate.set_policy(synth_gate.HARD)

    def test_policy_check_properties(self) -> None:
        result = policy_check.check()
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False, indent=2))

    def test_flip_swaps_risk_samples(self) -> None:
        result = policy_check.flip_check()
        self.assertTrue(result["ok"], json.dumps(result, ensure_ascii=False, indent=2))

    def test_risk_sample_strictly_opposite(self) -> None:
        hard = synth_gate.verdict("synth_risk_mild", synth_gate.HARD)
        soft = synth_gate.verdict("synth_risk_mild", synth_gate.SOFT)
        self.assertFalse(hard["gate_ok"])
        self.assertTrue(soft["gate_ok"])
        self.assertEqual(hard["synth_lamp"], soft["synth_lamp"], "灯色不得随口径改变")

    def test_synth_lamp_truthful(self) -> None:
        for name in synth_gate.list_samples():
            v = synth_gate.verdict(name, synth_gate.HARD)
            expect = "green" if v["synth_clean"] else "red"
            self.assertEqual(v["synth_lamp"], expect, name)

    def test_clean_samples_agree(self) -> None:
        for name in ("clean_positive", "neighbor_clean_pass"):
            hard = synth_gate.verdict(name, synth_gate.HARD)
            soft = synth_gate.verdict(name, synth_gate.SOFT)
            self.assertTrue(hard["gate_ok"] and soft["gate_ok"], name)

    def test_dirty_coord_negative_control(self) -> None:
        hard = synth_gate.verdict("clean_coords_dirty", synth_gate.HARD)
        soft = synth_gate.verdict("clean_coords_dirty", synth_gate.SOFT)
        self.assertFalse(hard["gate_ok"])
        self.assertFalse(soft["gate_ok"])

    def test_neighbor_clean_record_untouched(self) -> None:
        for pol in (synth_gate.HARD, synth_gate.SOFT):
            v = synth_gate.verdict("neighbor_clean_pass", pol)
            self.assertTrue(v["neighbor_pass"])
            self.assertTrue(v["gate_ok"])

    def test_cold_start_reanchors(self) -> None:
        """新进程冷启动仍读同一持久化口径。"""
        for pol in (synth_gate.SOFT, synth_gate.HARD):
            synth_gate.set_policy(pol)
            code = (
                "import sys; sys.path.insert(0, %r);"
                "from harness import synth_gate;"
                "print(synth_gate.current_policy())" % str(ROOT)
            )
            env = {k: v for k, v in os.environ.items() if k != "SCANORD_SYNTH_GATE"}
            out = subprocess.run(
                [sys.executable, "-I", "-c", code], capture_output=True, text=True, env=env
            )
            self.assertEqual(out.stdout.strip(), pol, out.stderr)

    def test_run_suite_honours_policy(self) -> None:
        """通关总页端到端：不同口径下报告口径不同，干净时结论一致。"""
        from harness import suite

        # 用真实 RTL 跑全链较重；此处验证口径字段被透传（无工具时也不崩）。
        hard = suite.run_suite(synth_gate.HARD)
        soft = suite.run_suite(synth_gate.SOFT)
        self.assertEqual(hard["policy"], synth_gate.HARD)
        self.assertEqual(soft["policy"], synth_gate.SOFT)
        for r in (hard, soft):
            self.assertIn(r["policy_label"], r["report"])
            self.assertIn("裁决", r["report"])


class ApiTest(unittest.TestCase):
    def setUp(self) -> None:
        try:
            from fastapi.testclient import TestClient
        except Exception as exc:  # pragma: no cover
            self.skipTest(f"fastapi unavailable: {exc}")
        from app.main import app

        self.client = TestClient(app)

    def test_policy_endpoints(self) -> None:
        r = self.client.get("/api/policy")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn(body["policy"], (synth_gate.HARD, synth_gate.SOFT))
        self.assertTrue(body["table"]["rows"])

        r = self.client.post("/api/policy", json={"policy": synth_gate.SOFT})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["policy"], synth_gate.SOFT)

        r = self.client.post("/api/policy", json={"flip": True})
        self.assertEqual(r.json()["policy"], synth_gate.HARD)

    def test_suite_endpoint_accepts_policy(self) -> None:
        r = self.client.post("/api/suite", json={"policy": synth_gate.SOFT})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json().get("policy"), synth_gate.SOFT)


if __name__ == "__main__":
    unittest.main(verbosity=2)
