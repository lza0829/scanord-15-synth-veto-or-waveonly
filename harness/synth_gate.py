# -*- coding: utf-8 -*-
"""综合净室裁决口径：锁存风险一票否决 vs 通关只跟波形坐标。

两条口径只在「综合亮风险」时分歧：
- hard（综合一票否决）：综合净室不干净则通关总页必灭，哪怕行距与坐标表面全过。
- soft（通关跟波形坐标）：通关总页只认行距/坐标是否可交付，不因综合告警单独判灭。

综合净室干净时，两条口径完全一致：通关 = 行距可交付 ∧ 坐标可交付。
口径选择是持久化的、冷启动后仍锚定同一套规则。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "data" / "runs"
SAMPLES = ROOT / "data" / "samples"
POLICIES = ROOT / "policies"
POLICY_FILE = RUNS / "synth_gate_policy.txt"

HARD = "hard"
SOFT = "soft"
DEFAULT = HARD

# 口径的对外中文名与夹具目录（策略空桩里已给出分叉描述）。
POLICY_META = {
    HARD: {
        "label": "综合一票否决",
        "policy_dir": "synth_gate_hard",
        "description": "综合净室亮风险即判灭通关总页，不采信表面上的行距/坐标通过。",
    },
    SOFT: {
        "label": "通关跟波形坐标",
        "policy_dir": "synth_gate_soft",
        "description": "通关总页只认行距与坐标是否可交付，综合风险不单独判灭。",
    },
}


def normalize(policy: str | None) -> str:
    if not policy:
        return DEFAULT
    p = policy.strip().lower()
    aliases = {
        "hard": HARD,
        "veto": HARD,
        "synth_veto": HARD,
        "综合一票否决": HARD,
        "soft": SOFT,
        "waveonly": SOFT,
        "wave_only": SOFT,
        "wave": SOFT,
        "通关跟波形坐标": SOFT,
    }
    return aliases.get(p, p if p in POLICY_META else DEFAULT)


def current_policy() -> str:
    """Persisted selection, else deterministic default (cold start re-anchors)."""
    env = os.environ.get("SCANORD_SYNTH_GATE")
    if env:
        return normalize(env)
    if POLICY_FILE.exists():
        try:
            return normalize(POLICY_FILE.read_text(encoding="utf-8").strip())
        except OSError:
            return DEFAULT
    return DEFAULT


def set_policy(policy: str) -> str:
    """Persist a policy choice so restarts keep the same verdict口径."""
    p = normalize(policy)
    RUNS.mkdir(parents=True, exist_ok=True)
    POLICY_FILE.write_text(p + "\n", encoding="utf-8")
    return p


def flip(policy: str | None = None) -> str:
    p = normalize(policy) if policy else current_policy()
    return set_policy(SOFT if p == HARD else HARD)


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "pass", "过", "通过"}


def read_sample(name: str) -> dict:
    path = SAMPLES / name / "sample.txt"
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def list_samples() -> list[str]:
    if not SAMPLES.exists():
        return []
    return sorted(p.name for p in SAMPLES.iterdir() if p.is_dir() and (p / "sample.txt").exists())


def sample_facts(name: str) -> dict:
    """Normalized booleans + notes for one sample."""
    raw = read_sample(name)
    synth_clean = _parse_bool(raw.get("synth_clean"), default=True)
    return {
        "name": name,
        "synth_clean": synth_clean,
        "synth_state": "clean" if synth_clean else "risk",
        "latch_risk": raw.get("latch_risk", "none" if synth_clean else "unknown"),
        "h_pass": _parse_bool(raw.get("h_pass")),
        "koord_pass": _parse_bool(raw.get("koord_pass")),
        "neighbor_pass": _parse_bool(raw.get("neighbor_pass")),
        "h_detail": raw.get("h_detail", ""),
        "koord_detail": raw.get("koord_detail", ""),
        "synth_detail": raw.get("synth_detail", ""),
    }


def verdict(name: str, policy: str | None = None) -> dict:
    """Apply one口径 to one sample; returns the three deliverable states."""
    pol = normalize(policy) if policy else current_policy()
    facts = sample_facts(name)
    h_ok = facts["h_pass"]
    coord_ok = facts["koord_pass"]

    if facts["synth_clean"]:
        gate_ok = h_ok and coord_ok
        rule = "综合干净：通关 = 行距 ∧ 坐标（两条口径一致）"
    elif pol == HARD:
        gate_ok = False
        rule = "综合亮风险：一票否决，通关必灭"
    else:
        gate_ok = h_ok and coord_ok
        rule = "综合亮风险：只认行距 ∧ 坐标，不因综合单独判灭"

    return {
        "sample": name,
        "policy": pol,
        "policy_label": POLICY_META[pol]["label"],
        "synth_clean": facts["synth_clean"],
        "synth_state": facts["synth_state"],
        "latch_risk": facts["latch_risk"],
        # 状态灯按样本实际情况如实呈现，不随口径变色。
        "synth_lamp": "green" if facts["synth_clean"] else "red",
        "h_deliverable": h_ok,
        "coord_deliverable": coord_ok,
        "gate_ok": gate_ok,
        "gate_state": "pass" if gate_ok else "fail",
        "rule": rule,
        "neighbor_pass": facts["neighbor_pass"],
        "detached": not facts["synth_clean"] and pol == SOFT and gate_ok,
    }


def evaluate_all(policy: str | None = None) -> list[dict]:
    pol = normalize(policy) if policy else current_policy()
    return [verdict(n, pol) for n in list_samples()]


def policy_axes(policy: str) -> str:
    d = POLICIES / POLICY_META[normalize(policy)]["policy_dir"] / "axes.txt"
    return d.read_text(encoding="utf-8", errors="replace") if d.exists() else ""


def policy_view() -> dict:
    pol = current_policy()
    meta = POLICY_META[pol]
    alt = SOFT if pol == HARD else HARD
    rows = [[v["sample"], "亮红" if v["synth_lamp"] == "red" else "亮绿",
             "可交付" if v["h_deliverable"] else "不可",
             "可交付" if v["coord_deliverable"] else "不可",
             "过" if v["gate_ok"] else "灭"] for v in evaluate_all(pol)]
    return {
        "title": "通关裁决口径",
        "summary": f"当前口径：{meta['label']} · {meta['description']}",
        "lines": [
            f"当前口径：{meta['label']}（{pol}）",
            f"对照口径：{POLICY_META[alt]['label']}（{alt}）",
            "综合净室干净时口径不生效：通关 = 行距 ∧ 坐标。",
            "综合亮风险时两条口径必须给出相反的亮绿/判灭；状态灯始终按样本如实亮色。",
            "邻签禁串上已亮绿的干净会话不被裁决改写。",
        ],
        "table": {
            "headers": ["样本", "综合灯", "行距", "坐标", "通关总页"],
            "rows": rows,
        },
        "policy": pol,
        "policy_label": meta["label"],
        "policies": [{"id": k, "label": v["label"], "description": v["description"]} for k, v in POLICY_META.items()],
        "ok": bool(rows),
    }


def samples_view() -> dict:
    """两份可核结果的页面化摘要：灯色如实 + 两条口径的裁决矩阵。"""
    pol = current_policy()
    alt = SOFT if pol == HARD else HARD
    lamp_rows = [
        [v["sample"], "有（%s）" % v["latch_risk"] if not v["synth_clean"] else "无",
         "亮红" if v["synth_lamp"] == "red" else "亮绿"]
        for v in evaluate_all(pol)
    ]
    matrix = {}
    for p in (HARD, SOFT):
        matrix[p] = {v["sample"]: ("过" if v["gate_ok"] else "灭") for v in evaluate_all(p)}
    matrix_rows = [
        [n, matrix[HARD][n], matrix[SOFT][n], "一致" if matrix[HARD][n] == matrix[SOFT][n] else "相反"]
        for n in list_samples()
    ]
    # 风险样本两口径必须相反，干净样本必须一致。
    consistent = all(
        (matrix[HARD][n] != matrix[SOFT][n]) == (not sample_facts(n)["synth_clean"])
        for n in list_samples()
    )
    return {
        "title": "裁决样本册",
        "summary": f"当前口径：{POLICY_META[pol]['label']}；逐样本灯色按实况，两条口径并排核对",
        "lines": [
            "样本源：data/samples/*/sample.txt",
            "同一风险样本：两条口径必须相反；干净对照两口径一致。",
            f"当前生效：{POLICY_META[pol]['label']}；翻转目标：{POLICY_META[alt]['label']}。",
        ],
        "table": {
            "headers": ["样本", "锁存风险", "综合灯"],
            "rows": lamp_rows,
        },
        "matrix": {
            "headers": ["样本", "综合一票否决", "通关跟波形坐标", "对照"],
            "rows": matrix_rows,
        },
        "policy": pol,
        "ok": consistent,
    }
