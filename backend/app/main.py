"""
场序控制面：只回 title/summary/lines/table/report/ok，禁止把原始结构包甩给页面。
"""

from __future__ import annotations

from typing import Any

from fastapi import Body, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from harness import dual_slot, suite, synth_gate

app = FastAPI(title="场序", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    # 裁决口径相关字段（仅在提供时透出）。
    for key in (
        "policy",
        "policy_label",
        "policies",
        "h_deliverable",
        "coord_deliverable",
        "synth_clean",
        "synth_lamp",
        "matrix",
    ):
        if key in payload:
            out[key] = payload[key]
    return out


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "场序控制面可用",
            "lines": ["扫描线时序观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/hline")
def api_hline():
    return ui_only(suite.run_simulation())


@app.get("/api/vline")
def api_vline():
    return ui_only(suite.vline_view())


@app.get("/api/sync")
def api_sync():
    return ui_only(suite.sync_view())


@app.post("/api/porch")
def api_porch():
    return ui_only(suite.run_porch())


@app.get("/api/window")
def api_window():
    return ui_only(suite.window_view())


@app.get("/api/coords")
def api_coords():
    return ui_only(suite.coords_view())


@app.post("/api/mid")
def api_mid():
    return ui_only(suite.run_mid())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.get("/api/dual")
def api_dual():
    return ui_only(dual_slot.dual_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.run_neighbor())


@app.post("/api/suite")
def api_suite(body: dict | None = Body(default=None)):
    policy = (body or {}).get("policy")
    return ui_only(suite.run_suite(policy))


@app.get("/api/policy")
def api_policy():
    return ui_only(synth_gate.policy_view())


@app.post("/api/policy")
def api_set_policy(body: dict | None = Body(default=None)):
    body = body or {}
    if body.get("flip"):
        synth_gate.flip()
    elif body.get("policy"):
        synth_gate.set_policy(body["policy"])
    return ui_only(synth_gate.policy_view())


@app.get("/api/policy/audit")
def api_policy_audit():
    """两份可核结果（JSON）：综合灯色 + 口径裁决矩阵。"""
    from harness import policy_check

    return policy_check.audit()


@app.get("/api/samples")
def api_samples():
    return ui_only(synth_gate.samples_view())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
