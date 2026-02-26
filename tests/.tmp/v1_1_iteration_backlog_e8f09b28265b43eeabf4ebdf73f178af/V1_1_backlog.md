# V1.1 Iteration Backlog

- Version Label: `stage10-step5-part1`
- Generated At (UTC): `2026-02-25T16:36:09Z`
- Handover Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_1_iteration_backlog_e8f09b28265b43eeabf4ebdf73f178af\handover.summary.json`
- Acceptance Summary: `D:\Kangle\Live_translator\tests\.tmp\v1_1_iteration_backlog_e8f09b28265b43eeabf4ebdf73f178af\acceptance.summary.json`

## Backlog Readiness
- backlog_status: `ready`
- handover_status: `pass`
- ready_for_distribution: `True`
- acceptance_status: `pass`
- total_item_count: `3`
- blocker_count: `0`

## Backlog Table
| Item ID | Title | Priority | Effort | Status | Target Version |
| --- | --- | --- | --- | --- | --- |
| V1_1_AUDIO_SOURCE_ROUTING | 应用级音源选择与路由 | P0 | L | proposed | v1.1 |
| V1_1_EXPORT_SRT_JSON | 新增 SRT/JSON 导出格式 | P0 | M | proposed | v1.1 |
| V1_1_LOCAL_ASR_ENHANCEMENT | 本地 ASR 质量与可用性增强 | P1 | L | proposed | v1.1 |

## Item Details
### V1_1_AUDIO_SOURCE_ROUTING - 应用级音源选择与路由
- Priority: `P0`
- Effort: `L`
- Rationale: 满足多场景下按应用选择捕捉音源，减少系统全局噪音干扰。
- Acceptance Criteria:
  - 可在 UI 选择系统全局或指定应用音源。
  - 音源切换后实时链路不断流并可恢复。
  - 错误提示可区分权限、设备不可用与目标应用不存在。

### V1_1_EXPORT_SRT_JSON - 新增 SRT/JSON 导出格式
- Priority: `P0`
- Effort: `M`
- Rationale: 满足字幕后处理和结构化数据分析场景。
- Acceptance Criteria:
  - 支持 SRT 与 JSON 两种导出格式。
  - 导出内容包含时间戳、原文、译文与会话标识。
  - 导出失败时提供可读错误信息并记录日志。

### V1_1_LOCAL_ASR_ENHANCEMENT - 本地 ASR 质量与可用性增强
- Priority: `P1`
- Effort: `L`
- Rationale: 降低本地模式门槛，提升离线可用性与识别质量稳定性。
- Acceptance Criteria:
  - 引导页可检测并提示模型状态与推荐配置。
  - 本地模式在缺模型时提供一键拉取/指引流程。
  - 本地模式在 live/video/meeting 场景达到约定质量阈值。


## Blockers
- None
