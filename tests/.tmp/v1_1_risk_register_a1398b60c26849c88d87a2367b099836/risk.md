# V1.1 Risk Register

- Version Label: `stage10-step5-part3`
- Generated At (UTC): `2026-02-25T16:49:39Z`
- Backlog Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_1_risk_register_a1398b60c26849c88d87a2367b099836\backlog.summary.json`
- Milestone Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_1_risk_register_a1398b60c26849c88d87a2367b099836\milestone.summary.json`

## Register Readiness
- register_status: `ready`
- backlog_status: `ready`
- plan_status: `ready`
- total_risk_count: `4`
- high_risk_count: `2`
- mitigation_missing_count: `0`
- owner_missing_count: `0`
- blocker_count: `0`

## Risk Table
| Risk ID | Level | Owner | Status | Title |
| --- | --- | --- | --- | --- |
| RISK_AUDIO_SOURCE_ROUTING_COMPLEXITY | high | audio | open | 应用级音源路由复杂度导致跨设备行为不一致 |
| RISK_EXPORT_FORMAT_COMPATIBILITY | medium | export | open | SRT/JSON 导出在边界时间戳上出现兼容性问题 |
| RISK_LOCAL_ASR_QUALITY_VARIANCE | high | asr_local | open | 本地 ASR 在真实场景中的质量波动超出阈值 |
| RISK_REALTIME_REGRESSION | medium | runtime | open | 新增功能引入实时链路回归 |

## Risk Details
### RISK_AUDIO_SOURCE_ROUTING_COMPLEXITY
- Title: 应用级音源路由复杂度导致跨设备行为不一致
- Level: `high`
- Owner: `audio`
- Trigger: 不同声卡/驱动环境下路由策略差异
- Mitigation: 建立设备兼容矩阵与回退策略，优先覆盖主流 WASAPI 设备。

### RISK_EXPORT_FORMAT_COMPATIBILITY
- Title: SRT/JSON 导出在边界时间戳上出现兼容性问题
- Level: `medium`
- Owner: `export`
- Trigger: 长会话或分片抖动导致时间戳精度偏差
- Mitigation: 统一时间戳归一化与导出 schema 校验，补充回归样本。

### RISK_LOCAL_ASR_QUALITY_VARIANCE
- Title: 本地 ASR 在真实场景中的质量波动超出阈值
- Level: `high`
- Owner: `asr_local`
- Trigger: 模型版本差异与硬件算力不足
- Mitigation: 引入质量基线评测脚本与模型推荐策略，提供降级提示。

### RISK_REALTIME_REGRESSION
- Title: 新增功能引入实时链路回归
- Level: `medium`
- Owner: `runtime`
- Trigger: 新增路径影响转录/翻译主循环时延
- Mitigation: 阶段性运行 real-chain 脚本并设置门禁阈值。


## Blockers
- None
