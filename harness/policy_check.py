# -*- coding: utf-8 -*-
"""口径自检：同一批样本在两条口径下的通关总页裁决必须满足既定性质。

输出两份可核结果：
1) 每个样本的「综合灯色」按样本实际亮绿/亮红，不随口径变化；
2) 行距可交付 / 坐标可交付 / 通关总页，三者按所选口径一致；邻签干净记录不被改写。
"""
from __future__ import annotations

from harness import synth_gate


RISK_SAMPLE = "synth_risk_mild"
HEAVY_GROUP = ["synth_risk_heavy_a", "synth_risk_heavy_b"]
POSITIVE = "clean_positive"
NEGATIVE = "clean_coords_dirty"
NEIGHBOR = "neighbor_clean_pass"


def _by_sample(policy: str) -> dict[str, dict]:
    return {v["sample"]: v for v in synth_gate.evaluate_all(policy)}


def check() -> dict:
    hard = _by_sample(synth_gate.HARD)
    soft = _by_sample(synth_gate.SOFT)
    items: list[dict] = []

    def add(name: str, ok: bool, detail: str) -> None:
        items.append({"check": name, "ok": bool(ok), "detail": detail})

    if not hard or not soft:
        add("样本齐备", False, "data/samples 下没有样本")
        return {"ok": False, "checks": items}

    # 1. 同一风险样本，两口径必须截然相反。
    h, s = hard[RISK_SAMPLE], soft[RISK_SAMPLE]
    add(
        "风险样本口径相反",
        h["gate_ok"] != s["gate_ok"],
        f"hard={h['gate_state']} soft={s['gate_state']}",
    )
    add(
        "风险样本灯色一致",
        h["synth_lamp"] == s["synth_lamp"] == "red",
        f"hard={h['synth_lamp']} soft={s['synth_lamp']}",
    )

    # 2. 风险更明显的一组样本，口径一以贯之（同口径内裁决一致）。
    for pol, table in (("hard", hard), ("soft", soft)):
        states = [table[n]["gate_ok"] for n in HEAVY_GROUP]
        add(
            f"{pol} 口径在重风险组一致",
            len(set(states)) == 1 and states[0] == (pol == "soft"),
            f"states={states}",
        )
    for n in HEAVY_GROUP:
        add(
            f"{n} 两口径相反",
            hard[n]["gate_ok"] != soft[n]["gate_ok"],
            f"hard={hard[n]['gate_state']} soft={soft[n]['gate_state']}",
        )
        add(
            f"{n} 灯色如实亮红",
            hard[n]["synth_lamp"] == soft[n]["synth_lamp"] == "red",
            "red/red",
        )

    # 3. 综合干净的正向对照：两口径都亮绿。
    add(
        "正向对照两口径亮绿",
        hard[POSITIVE]["gate_ok"] and soft[POSITIVE]["gate_ok"],
        f"hard={hard[POSITIVE]['gate_state']} soft={soft[POSITIVE]['gate_state']}",
    )
    add(
        "正向对照灯色如实亮绿",
        hard[POSITIVE]["synth_lamp"] == soft[POSITIVE]["synth_lamp"] == "green",
        "green/green",
    )

    # 4. 综合干净但坐标弄脏的负对照：两口径都判灭。
    add(
        "负对照两口径判灭",
        (not hard[NEGATIVE]["gate_ok"]) and (not soft[NEGATIVE]["gate_ok"]),
        f"hard={hard[NEGATIVE]['gate_state']} soft={soft[NEGATIVE]['gate_state']}",
    )
    add(
        "负对照坐标不可交付",
        not hard[NEGATIVE]["coord_deliverable"] and not soft[NEGATIVE]["coord_deliverable"],
        "坐标不可交付",
    )

    # 5. 邻路干净会话不被裁决改写。
    add(
        "邻签干净记录两口径仍绿",
        hard[NEIGHBOR]["gate_ok"] and soft[NEIGHBOR]["gate_ok"] and hard[NEIGHBOR]["neighbor_pass"],
        f"hard={hard[NEIGHBOR]['gate_state']} soft={soft[NEIGHBOR]['gate_state']}",
    )

    # 6. 三态一致：行距/坐标/通关按口径自洽。
    for pol, table in (("hard", hard), ("soft", soft)):
        for n, v in table.items():
            if v["synth_clean"]:
                expect = v["h_deliverable"] and v["coord_deliverable"]
            else:
                expect = (
                    v["h_deliverable"] and v["coord_deliverable"]
                    if pol == "soft"
                    else False
                )
            add(f"{pol}/{n} 三态自洽", v["gate_ok"] == expect, f"gate={v['gate_state']}")

    ok = all(i["ok"] for i in items)
    return {"ok": ok, "checks": items}


def flip_check(save_policy: bool = False) -> dict:
    """翻到对面后，风险样本的亮绿/判灭互换，重风险组跟随。

    save_policy=False 时只验证翻转性质，并恢复原口径（只读自检）。
    """
    original = synth_gate.current_policy()
    before = {n: synth_gate.verdict(n, synth_gate.HARD) for n in [RISK_SAMPLE] + HEAVY_GROUP}
    synth_gate.set_policy(synth_gate.HARD)
    synth_gate.flip()
    after_pol = synth_gate.current_policy()
    after = {n: synth_gate.verdict(n) for n in [RISK_SAMPLE] + HEAVY_GROUP}
    if not save_policy:
        synth_gate.set_policy(original)
    items = [
        {
            "check": f"{n} 翻转互换",
            "ok": before[n]["gate_ok"] != after[n]["gate_ok"],
            "detail": f"before={before[n]['gate_state']} after={after[n]['gate_state']}",
        }
        for n in before
    ]
    return {"ok": all(i["ok"] for i in items), "policy_after": after_pol, "checks": items}


def audit() -> dict:
    """Two auditable deliverables:
    1) synth lamp colour per sample, truthful to the sample (independent of policy);
    2) 行距/坐标/通关 tri-state per policy, plus neighbor-clean records untouched.
    Also persists both as JSON under data/runs for offscreen review.
    """
    import json

    from harness import synth_gate

    lamps = []
    for name in synth_gate.list_samples():
        facts = synth_gate.sample_facts(name)
        hard = synth_gate.verdict(name, synth_gate.HARD)
        soft = synth_gate.verdict(name, synth_gate.SOFT)
        lamps.append(
            {
                "sample": name,
                "synth_clean": facts["synth_clean"],
                "lamp": "green" if facts["synth_clean"] else "red",
                "lamp_consistent": hard["synth_lamp"] == soft["synth_lamp"],
            }
        )

    matrix = {}
    for pol in (synth_gate.HARD, synth_gate.SOFT):
        matrix[pol] = [
            {
                "sample": v["sample"],
                "h_deliverable": v["h_deliverable"],
                "coord_deliverable": v["coord_deliverable"],
                "gate_ok": v["gate_ok"],
                "neighbor_pass": v["neighbor_pass"],
            }
            for v in synth_gate.evaluate_all(pol)
        ]

    result = {
        "deliverable_1_synth_lamp": lamps,
        "deliverable_2_verdict_matrix": matrix,
        "checks": check()["checks"],
        "flip": flip_check(),
    }
    out = synth_gate.RUNS
    out.mkdir(parents=True, exist_ok=True)
    (out / "policy_audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    result = check()
    for i in result["checks"]:
        print(f"[{'OK' if i['ok'] else 'FAIL'}] {i['check']} :: {i['detail']}")
    print("POLICY_CHECK_PASS" if result["ok"] else "POLICY_CHECK_FAIL")
    raise SystemExit(0 if result["ok"] else 1)
