# 场序 scanord

扫描线时序控制器（行/场同步 · 消隐 · 有效像素窗）。

合取：波形仿真过 ∧ 中途清场 ∧ 肩宽装载 ∧ 综合无锁存 ∧ 双册对读 ∧ 并跑区分 ∧ 坐标对拍。

综合净室干净时沿用上述原合取；综合净室亮出锁存风险时，通关总页按可切换的口径裁决：

- 综合一票否决（`hard`）：综合净室未过即判灭通关总页。
- 通关跟波形坐标（`soft`）：通关总页只认行距与坐标可交付，不因综合告警单独判灭。

口径持久化在 `data/runs/synth_gate_policy.txt`（亦可用 `SCANORD_SYNTH_GATE` 覆盖），
冷启动仍锚定同一套口径。样本在 `data/samples/`，观测页为「通关裁决」（`/policy`）。

```sh
sh scripts/run_policy.sh   # 口径性质自检
sh scripts/run_tests.sh    # 口径回归测试
```

```sh
docker compose up -d --build
# 观测 http://127.0.0.1:9700
# API   http://127.0.0.1:14700/api/health
```

体量：多模块 RTL、4+ 激励、20 夹具、30 策略空桩、11 页中文观测（右侧索引杂志栏，非双槽换皮）。
