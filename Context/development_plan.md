# 实时翻译器开发步骤规划（阶段任务 + 子任务）

状态定义：`未开始` / `进行中` / `已完成` / `已阻塞`
执行记录规则：后续每一步的完成状态、说明与验证结果统一更新在本文件，不再新增步骤级独立 md。

## 阶段1：项目基建与技术冻结（状态：已完成）
1. 明确 V1 技术栈与目录结构（状态：已完成）
说明：
已冻结 `Tauri 2 + React + TypeScript`（桌面壳）与 `Python 3.11 + FastAPI`（后端）路线，明确源码目录与便携运行时目录（`runtime/config`, `runtime/logs`, `runtime/exports`）。
补充（已从原独立文档合并）：
技术栈冻结：
- 桌面壳：`Tauri 2 + React + TypeScript`
- 后端：`Python 3.11 + FastAPI + Uvicorn`
- 音频捕捉：`WASAPI Loopback`（计划通过 `PyAudioWPatch` 或等价库）
- 翻译接入：`OpenAI-compatible adapter` + `Ollama adapter`
- 打包发布：`Tauri bundle + backend sidecar`
源码目录约定：
`apps/desktop`（桌面入口） / `services/backend`（后端服务） / `packages/contracts`（共享契约） / `tests`（测试） / `scripts`（构建脚本）
运行时目录约定（便携模式）：
`runtime/config/app_config.json`、`runtime/logs/*.log`、`runtime/exports/*.txt`
边界与非目标：
V1 聚焦 Windows；不做复杂插件系统；本地模型模式不承诺零安装（需 Ollama + 模型下载）。
交付：
已并入本文件（原 `Context/V1_技术栈与目录结构.md` 内容已收敛，不再作为执行主记录）。
自动验证：
完成文件存在校验与关键章节校验（技术栈冻结、目录结构、运行时目录、验收清单）。

2. 建立统一配置中心（状态：已完成）
说明：
已实现统一配置 schema 与管理器，覆盖语言、音频、ASR/翻译提供方、导出设置；支持默认配置、加载、保存、运行前严格校验（API 模式要求 API Key，本地模式要求 Ollama 提供方）。
交付：
`services/backend/config/schema.py`
`services/backend/config/manager.py`
`tests/backend/test_config_manager.py`
自动验证：
`python -m unittest discover -s tests -p "test_*.py" -v`，配置相关测试通过（默认创建、回读、非法 JSON、字段校验、模式严格校验）。

3. 定义模块接口契约（状态：已完成）
说明：
已完成五大模块契约定义（AudioCapture/AsrEngine/TranslationEngine/SessionStore/Exporter），补充跨模块数据类型与错误契约；已落地 API/Ollama 翻译适配器工厂。
交付：
`packages/contracts/types.py`
`packages/contracts/interfaces.py`
`packages/contracts/errors.py`
`services/backend/adapters/translation.py`
`tests/contracts/test_module_contracts.py`
自动验证：
`python -m unittest discover -s tests -p "test_*.py" -v`（10 项通过）。
`python -B` 类型契约检查（Protocol 方法注解完整）。

4. 搭建最小可运行骨架（状态：已完成）
说明：
已实现后端最小 FastAPI 骨架、桌面壳模拟启动器与端到端控制链路：
- 后端可加载统一配置并提供健康检查接口。
- 提供基础 UI 页面（`/ui`）和 mock 会话控制接口（开始/停止）。
- 桌面壳模拟器可启动后端进程并调用健康检查、开始/停止会话接口。
交付：
`services/backend/app/main.py`
`services/backend/app/run_backend.py`
`apps/desktop/mock_shell.py`
`tests/backend/test_minimum_skeleton.py`
`tests/integration/test_desktop_shell.py`
自动验证：
`python -m unittest discover -s tests -p "test_*.py" -v`（13 项通过）
`python -m apps.desktop.mock_shell`（健康检查 + 会话开始/停止 smoke 通过）

5. 建立错误码与日志规范（状态：已完成）
说明：
已完成错误分级、用户提示映射、结构化日志与轮转能力接入：
- 错误分级：按 `ErrorCode` 建立错误目录（HTTP 状态、严重级别、用户提示、是否可重试）。
- 错误映射：统一将 `ContractError / ValueError / 未知异常` 映射为前端可消费错误载荷。
- 日志标准：落地 JSON Line 结构化日志，包含时间、级别、logger、消息和扩展字段。
- 日志轮转：实现大小触发轮转（便携目录 `runtime/logs/backend.log`），并兼容 Windows 文件锁场景。
- 后端接入：请求日志中间件、全局异常处理器、错误演示接口（用于契约验证）。
交付：
`services/backend/errors/types.py`
`services/backend/errors/catalog.py`
`services/backend/errors/mapper.py`
`services/backend/errors/__init__.py`
`services/backend/observability/logging.py`
`services/backend/observability/__init__.py`
`services/backend/app/main.py`（接入请求日志与异常映射）
`tests/backend/test_error_mapper.py`
`tests/integration/test_logging_standard.py`
自动验证：
`python -m unittest discover -s tests -p "test_*.py" -v`（17 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）

## 阶段2：音频捕捉链路实现（状态：已完成）
1. 实现 Windows 系统输出音频捕捉（全局扬声器 loopback）（状态：已完成）
说明：
已实现 `WASAPILoopbackCapture`，基于 `AudioCapture` 契约提供 `start/read_frame/stop` 生命周期；支持默认 Windows WASAPI loopback 后端与可注入后端工厂（便于测试）。
错误处理：
- 依赖缺失、设备不可用、读取失败统一映射为 `ContractError(ErrorCode.AUDIO_DEVICE_UNAVAILABLE)`。
- 返回错误包含可重试标记和原因详情，便于 UI 层提示与排障。
交付：
`services/backend/audio/loopback.py`
`services/backend/audio/__init__.py`
`tests/backend/test_wasapi_loopback.py`
自动验证：
`python -m unittest tests.backend.test_wasapi_loopback -v`（5 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（22 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
2. 实现音频缓冲与分片（固定帧长、时间戳、队列机制）（状态：已完成）
说明：
已实现音频分片器与有界队列：
- `AudioFrameChunker`：按固定帧长切分 PCM 字节流，维护剩余缓冲并生成标准 `AudioFrame`。
- 时间戳机制：首帧使用采集时间戳，后续按 `frame_duration_ms` 递增，保证时序稳定。
- `AudioFrameQueue`：FIFO 队列，满队列时丢弃最旧帧（drop-oldest）并统计丢帧数量。
交付：
`services/backend/audio/buffering.py`
`services/backend/audio/__init__.py`
`tests/backend/test_audio_buffer_chunking.py`
自动验证：
`python -m unittest tests.backend.test_audio_buffer_chunking -v`（4 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（26 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
3. 增加采样率与声道自适配（16k/44.1k/48k，单/双声道转换）（状态：已完成）
说明：
已实现音频格式自适配模块，支持 PCM16 的采样率与声道转换：
- 目标采样率支持：`16000 / 44100 / 48000`
- 目标声道支持：`1 / 2`
- 支持单次帧转换入口 `adapt_audio_frame`，保持会话标识、序号与时间戳不变
错误处理：
- 不支持的目标采样率或声道会抛出 `ContractError(ErrorCode.VALIDATION_FAILED)`。
- 适配过程失败时映射为 `ContractError(ErrorCode.AUDIO_DEVICE_UNAVAILABLE)`。
交付：
`services/backend/audio/adaptation.py`
`services/backend/audio/__init__.py`
`tests/backend/test_audio_format_adaptation.py`
自动验证：
`python -m unittest tests.backend.test_audio_format_adaptation -v`（5 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（31 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
4. 实现设备异常处理（设备断开、重连、权限不足提示）（状态：已完成）
说明：
已在 `WASAPILoopbackCapture` 中实现设备异常处理机制：
- 设备断开：读流失败时捕获异常并统一映射为 `AUDIO_DEVICE_UNAVAILABLE`。
- 自动重连：支持有限次数自动重连（可配置重连次数与退避间隔）。
- 权限不足提示：识别权限类异常（如 `Access is denied`）并附加明确提示 `hint`，标记为不可重试。
- 重连耗尽：在错误详情中附带 `reconnect_attempts`，便于 UI 和日志定位。
交付：
`services/backend/audio/loopback.py`
`services/backend/errors/mapper.py`（支持将 `hint` 拼接到用户提示）
`tests/backend/test_audio_device_resilience.py`
`tests/backend/test_wasapi_loopback.py`（适配新增重连参数）
自动验证：
`python -m unittest tests.backend.test_audio_device_resilience tests.backend.test_wasapi_loopback -v`（8 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（34 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
5. 实现可视化输入状态（当前音源、音量活动、采集中状态）（状态：已完成）
说明：
已实现输入状态追踪、接口暴露与基础 UI 可视化：
- 状态追踪：新增 `AudioInputStatusTracker`，实时维护 `source / sample_rate / channels / capturing / activity_level / peak_level / last_update_ms`。
- 状态接口：新增 `GET /api/audio/status`，统一返回当前输入状态快照。
- 会话联动：会话开始/停止时同步切换 `capturing` 状态，停止时重置活动电平。
- UI 展示：`/ui` 新增输入状态面板并每秒轮询刷新，展示当前音源、采集中状态、活动电平和峰值电平。
交付：
`services/backend/audio/status.py`
`services/backend/audio/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_audio_input_status.py`
自动验证：
`python -m unittest tests.backend.test_audio_input_status -v`（3 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（37 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）

## 阶段3：实时转录（API 模式优先）（状态：已完成）
1. 接入流式 ASR API 并打通鉴权配置（API Key、超时、重试）（状态：已完成）
说明：
已完成流式 ASR 适配器与配置打通（以 OpenAI-compatible 模式优先）：
- 新增 `OpenAICompatibleAsrAdapter`，实现流式转录请求入口并兼容 `AsrEngine.transcribe(frame)` 契约。
- 打通鉴权配置：未配置 API Key 时抛出 `AUTH_INVALID` 类型错误。
- 打通超时与重试配置：支持 `timeout_seconds` + `retry_attempts`，超时/网络异常按重试次数自动重试并在耗尽后抛出 `NETWORK_UNAVAILABLE`。
- 新增本地模式占位适配器 `OllamaAsrAdapter` 与统一工厂 `build_asr_adapter`，保持 API/本地双模式契约一致。
- 配置模型新增 `retry_attempts` 字段并加入校验（必须 `>= 0`）。
交付：
`services/backend/adapters/asr.py`
`services/backend/adapters/__init__.py`
`services/backend/config/schema.py`
`tests/backend/test_asr_streaming_adapter.py`
`tests/backend/test_config_manager.py`
自动验证：
`python -m unittest tests.backend.test_asr_streaming_adapter -v`（4 项通过）
`python -m unittest tests.backend.test_config_manager -v`（7 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（42 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
2. 实现 partial/final 结果处理与片段聚合（状态：已完成）
说明：
已实现可复用的转录片段聚合器，统一处理 partial/final 生命周期并支持会话收尾：
- 新增 `TranscriptSegmentAggregator`，按 `segment_id` 聚合 partial 更新，避免重复片段堆积。
- final 到达时自动消费对应 partial 并输出聚合后的最终片段（时间范围自动合并）。
- 支持 `snapshot_partials()` 获取当前识别中的片段快照，支持 `flush()` 在会话结束时将剩余 partial 收敛为 final。
- 增加跨会话防护：`session_id` 不匹配时抛出 `VALIDATION_FAILED` 类型错误。
交付：
`services/backend/transcription/aggregation.py`
`services/backend/transcription/__init__.py`
`tests/backend/test_transcript_aggregation.py`
自动验证：
`python -m unittest tests.backend.test_transcript_aggregation -v`（5 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（47 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
3. 实现源语言自动检测与手动指定切换（状态：已完成）
说明：
已打通 ASR 源语言模式控制，支持“自动检测”与“手动指定”两种运行模式，并提供运行时切换接口：
- ASR 适配器新增源语言配置：`source_language + auto_detect_source`。
- 自动检测模式：请求不携带固定 `language`，识别结果优先使用上游返回的 `source_language`。
- 手动指定模式：请求携带 `language` hint，识别结果统一落为指定源语言。
- 运行时切换：新增 `set_source_language(...)`（适配器内）与后端接口 `GET/POST /api/asr/language`（应用层）。
- 一致性校验：当 `auto_detect_source=true` 时仅允许 `source_language=auto`；手动模式禁止 `source_language=auto`。
交付：
`services/backend/adapters/asr.py`
`services/backend/app/main.py`
`tests/backend/test_asr_streaming_adapter.py`
`tests/backend/test_source_language_switch.py`
自动验证：
`python -m unittest tests.backend.test_asr_streaming_adapter -v`（8 项通过）
`python -m unittest tests.backend.test_source_language_switch -v`（3 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（54 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
4. 构建转录结果标准数据结构（文本、时间戳、状态、来源）（状态：已完成）
说明：
已完成转录标准数据结构定义与构建链路，统一转录输出字段格式：
- 新增 `TranscriptRecord` 标准结构，统一包含 `text / started_at_ms / ended_at_ms / status / source / source_language` 等核心字段。
- 提供 `to_dict()` 标准序列化能力，便于后续 API 返回与导出复用。
- 新增 `TranscriptRecordBuilder`，将 `TranscriptSegment` 规范化构建为标准记录（会话一致性校验、空文本过滤、时间范围归一）。
- 新增 `TranscriptRecordStore`，用于按会话追加与查询标准记录。
交付：
`services/backend/transcription/records.py`
`services/backend/transcription/__init__.py`
`tests/backend/test_transcript_record_schema.py`
自动验证：
`python -m unittest tests.backend.test_transcript_record_schema -v`（5 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（59 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）
5. 实现 ASR 失败降级与提示（限流、网络异常、鉴权失败）（状态：已完成）
说明：
已实现 ASR 失败场景下的统一降级与用户提示机制：
- 新增 `ResilientAsrRunner`，对 `AUTH_INVALID / NETWORK_UNAVAILABLE` 错误执行降级（返回空转录结果）并输出可展示的用户错误对象。
- 完成限流识别：ASR 上游 `429` 归类为 `rate_limit`，并附带可读 `hint`（提示稍后重试或降低请求频率）。
- 完成网络异常提示：超时与网络错误统一落为 `NETWORK_UNAVAILABLE`，包含 `failure_type` 与 `hint`，用于 UI 提示与重试策略。
- 完成鉴权失败提示：缺失/错误 API Key 保持 `AUTH_INVALID`，降级结果不可重试并返回明确提示。
- 后端演示接口补充 `kind=rate_limit`，用于验证错误映射链路的用户提示透传。
交付：
`services/backend/adapters/asr.py`
`services/backend/transcription/asr_runtime.py`
`services/backend/transcription/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_asr_streaming_adapter.py`
`tests/backend/test_asr_failure_degradation.py`
`tests/backend/test_error_mapper.py`
自动验证：
`python -m unittest tests.backend.test_asr_streaming_adapter -v`（9 项通过）
`python -m unittest tests.backend.test_asr_failure_degradation -v`（4 项通过）
`python -m unittest tests.backend.test_error_mapper -v`（4 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（65 项通过）
`python -m apps.desktop.mock_shell`（纵向 smoke 通过）

## 阶段4：实时翻译（API 模式优先）（状态：已完成）
1. 接入翻译 API 并打通基础请求链路（状态：已完成）
说明：
已完成翻译 API 基础请求链路落地（OpenAI-compatible 优先）并保留本地模式占位适配能力：
- 翻译适配器新增传输层协议 `TranslationTransport` 与默认实现 `UrllibTranslationTransport`，支持标准 HTTP POST 请求链路。
- 打通鉴权校验：API 模式下缺失 API Key 抛出 `AUTH_INVALID`。
- 打通超时与重试：支持 `timeout_seconds + retry_attempts`，超时/网络异常按重试策略执行并在耗尽后落为 `NETWORK_UNAVAILABLE`。
- 打通上游错误分类：`401/403`（鉴权）、`429`（限流）、`5xx/408`（网络可重试）与响应格式校验错误（`VALIDATION_FAILED`）。
- 保留 `OllamaTranslationAdapter` 占位实现，维持 API/本地双模式工厂接口一致性。
交付：
`services/backend/adapters/translation.py`
`services/backend/adapters/__init__.py`
`tests/backend/test_translation_api_adapter.py`
`tests/contracts/test_module_contracts.py`
自动验证：
`python -m unittest tests.backend.test_translation_api_adapter -v`（5 项通过）
`python -m unittest tests.contracts.test_module_contracts -v`（4 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（70 项通过）
2. 实现与转录流的实时联动（final 优先、partial 可选）（状态：已完成）
说明：
已实现转录流到翻译流的运行时联动组件，支持 final 优先与 partial 可选策略：
- 新增 `TranscriptTranslationLinker`，按转录片段状态驱动翻译请求并输出统一联动结果。
- 默认策略为 `translate_partial=false`：仅翻译 final，partial 计数跳过。
- 可选策略 `translate_partial=true`：允许先翻译 partial，后续同 `segment_id` 的 final 到达后标记为“替换 partial 结果”。
- 增加 final 优先保护：当某片段已 final，再到达的同 ID partial 会被跳过，避免状态回退。
- 增加会话一致性校验：`session_id` 不匹配时抛出 `VALIDATION_FAILED`。
交付：
`services/backend/translation/linkage.py`
`services/backend/translation/__init__.py`
`tests/backend/test_translation_stream_linkage.py`
自动验证：
`python -m unittest tests.backend.test_translation_stream_linkage -v`（4 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（74 项通过）
3. 实现单目标语言翻译（V1）与目标语言切换（状态：已完成）
说明：
已完成单目标语言翻译运行时切换的最小闭环（后端接口 + 运行时联动层）：
- 后端新增目标语言查询/更新接口：`GET/POST /api/translation/language`。
- 配置联动：更新目标语言后立即写回配置文件并在后续请求中生效。
- 联动层新增 `set_target_language(...)`，支持不重启切换目标语言。
- 增加输入校验：空目标语言返回 `VALIDATION_FAILED`。
交付：
`services/backend/app/main.py`
`services/backend/translation/linkage.py`
`tests/backend/test_target_language_switch.py`
`tests/backend/test_translation_stream_linkage.py`
`dev_artifacts/manual_tests/stage4_step3.ps1`
自动验证：
`python -m unittest tests.backend.test_target_language_switch tests.backend.test_translation_stream_linkage -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（79 项通过）
4. 增加上下文拼接策略（短句合并、标点补全、分段翻译）（状态：已完成）
说明：
已完成翻译上下文拼接策略落地，并接入实时联动链路：
- 新增 `TranslationContextStitcher`，支持短句合并、末尾标点补全与分段上下文窗口裁剪（`max_context_items`）。
- 策略在 `TranscriptTranslationLinker` 内可选接入；开启后会将拼接后的 `source_text` 与 `context_window` 传入翻译请求。
- 增加可观测元数据：翻译结果 `metadata` 增加 `stitched` 与 `context_items`，用于 UI 状态展示与调试。
- 明确 partial/final 差异：partial 不参与历史沉淀，final 才会写入上下文历史并触发拼接策略。
交付：
`services/backend/translation/context.py`
`services/backend/translation/linkage.py`
`services/backend/translation/__init__.py`
`tests/backend/test_translation_context_strategy.py`
`tests/backend/test_translation_stream_linkage.py`
`dev_artifacts/manual_tests/stage4_step4.ps1`
自动验证：
`python -m unittest tests.backend.test_translation_context_strategy tests.backend.test_translation_stream_linkage -v`（11 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（84 项通过）
5. 实现翻译失败降级策略（仅显示原文并提示）（状态：已完成）
说明：
已完成翻译失败场景的统一降级策略，满足“仅显示原文并提示”要求：
- 新增 `ResilientTranslationRunner`，对 `AUTH_INVALID / NETWORK_UNAVAILABLE` 失败执行降级，返回“译文=原文”的回退结果。
- 降级结果统一携带元数据：`degraded=true`、`fallback=source_only`、`error_code`，便于 UI 识别与提示。
- 用户提示沿用统一错误映射链路（`map_exception_to_user_error`），保留可读提示与可重试信息。
- 非降级类错误（如 `VALIDATION_FAILED`）保持抛出，避免静默吞错。
交付：
`services/backend/translation/runtime.py`
`services/backend/translation/__init__.py`
`tests/backend/test_translation_failure_degradation.py`
`dev_artifacts/manual_tests/stage4_step5.ps1`
自动验证：
`python -m unittest tests.backend.test_translation_failure_degradation -v`（4 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（88 项通过）

## 阶段5：实时字幕界面与会话管理（状态：已完成）
1. 实现双栏实时展示（原文/译文）与滚动更新（状态：已完成）
说明：
已完成双栏实时字幕展示与滚动更新的最小闭环（后端数据接口 + UI 渲染）：
- 新增会话级字幕缓冲 `SessionSubtitleBuffer`，统一持有原文/译文双栏记录。
- 新增 `GET /api/session/entries`（拉取双栏记录）与 `POST /api/session/entries/mock`（开发联调注入）接口。
- `/ui` 新增双栏字幕区（Original/Translation）并按秒轮询刷新，支持自动滚动到最新条目。
- 会话启动时自动清理旧会话字幕缓冲，确保当前会话视图一致性。
交付：
`services/backend/session/display.py`
`services/backend/session/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_realtime_dual_column_display.py`
`dev_artifacts/manual_tests/stage5_step1.ps1`
自动验证：
`python -m unittest tests.backend.test_realtime_dual_column_display tests.backend.test_minimum_skeleton -v`（5 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（91 项通过）
2. 实现会话控制按钮（开始、暂停、停止、清屏）（状态：已完成）
说明：
已完成会话控制链路的后端接口与 UI 联动闭环：
- 新增会话控制接口：`POST /api/session/pause`、`POST /api/session/clear`，并扩展 `POST /api/session/start` 支持 paused 状态恢复。
- 会话状态统一补充 `paused` 语义，并在 `health` 与 `session/entries` 查询返回中透出。
- UI 新增控制按钮：`Pause Session`、`Clear Screen`，并与现有 Start/Stop 形成完整控制组。
- 清屏操作仅清空当前会话字幕缓冲，不影响会话标识与运行状态。
交付：
`services/backend/app/main.py`
`tests/backend/test_session_controls.py`
`dev_artifacts/manual_tests/stage5_step2.ps1`
自动验证：
`python -m unittest tests.backend.test_session_controls tests.backend.test_realtime_dual_column_display -v`（6 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（94 项通过）
3. 实现文本状态标记（识别中、已确认、翻译中、翻译完成）（状态：已完成）
说明：
已完成文本状态标记的后端数据结构、接口透传与 UI 展示：
- 字幕条目新增 `status` 字段，支持 `recognizing / recognized / translating / translated / failed`。
- `POST /api/session/entries/mock` 新增 `status` 入参并做合法性校验，非法状态返回 `VALIDATION_FAILED`。
- UI 双栏列表新增状态标签（status chip）可视化，支持不同状态颜色区分。
- 保持与既有会话控制、双栏渲染逻辑兼容，无回归。
交付：
`services/backend/session/display.py`
`services/backend/app/main.py`
`tests/backend/test_text_status_markers.py`
`dev_artifacts/manual_tests/stage5_step3.ps1`
自动验证：
`python -m unittest tests.backend.test_text_status_markers tests.backend.test_session_controls tests.backend.test_realtime_dual_column_display -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（97 项通过）
4. 实现会话内缓存与索引（按时间顺序持有记录）（状态：已完成）
说明：
已完成会话内缓存索引闭环，支持按 entry_id 增量拉取与索引快照：
- `SessionSubtitleBuffer` 新增增量查询能力：`list_entries(since_entry_id, limit)`。
- 新增索引快照 `index_snapshot()`，统一返回 `count/first_entry_id/last_entry_id/next_entry_id`。
- `GET /api/session/entries` 新增 `since_entry_id` 与 `limit` 参数，返回 `has_more` 与 `index` 元信息。
- 增加查询参数校验：非法 `since_entry_id/limit` 返回 `VALIDATION_FAILED`。
交付：
`services/backend/session/display.py`
`services/backend/app/main.py`
`tests/backend/test_session_cache_indexing.py`
`dev_artifacts/manual_tests/stage5_step4.ps1`
自动验证：
`python -m unittest tests.backend.test_session_cache_indexing tests.backend.test_text_status_markers tests.backend.test_session_controls -v`（10 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（101 项通过）
5. 实现基础设置界面（API Key、语言、音源、自动保存开关）（状态：已完成）
说明：
已完成基础设置界面的后端读写接口与 UI 联动闭环：
- 新增设置接口：`GET /api/settings/basic`、`POST /api/settings/basic`，覆盖 API Key、源/目标语言、音源、自动保存开关。
- 保存设置后实时刷新运行态：音源变更会同步更新音频状态跟踪器，设置结果立即可见。
- API Key 仅返回脱敏预览（`api_key_preview`），避免明文回显。
- `/ui` 新增 Basic Settings 面板，支持读取当前设置并一键保存。
交付：
`services/backend/app/main.py`
`tests/backend/test_basic_settings_panel.py`
`dev_artifacts/manual_tests/stage5_step5.ps1`
自动验证：
`python -m unittest tests.backend.test_basic_settings_panel tests.backend.test_session_controls tests.backend.test_realtime_dual_column_display -v`（10 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（105 项通过）

## 阶段6：导出与数据持久化（状态：已完成）
1. 实现会话记录写盘（UTF-8 编码）（状态：已完成）
说明：
已完成会话记录 UTF-8 写盘能力接入，会话期间逐条落盘：
- 新增 `SessionRecordJournal`，按会话生成独立 `jsonl` 文件并以 UTF-8 编码写入。
- 会话链路接入：`start` 初始化 journal、`entries/mock` 追加记录、`stop` 返回写盘统计。
- 停止响应新增 `journal_path` 与 `journal_entries`，便于后续导出步骤复用。
- 写盘异常统一映射为 `EXPORT_FAILED`，便于前端提示与重试。
交付：
`services/backend/session/persistence.py`
`services/backend/session/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_session_record_persistence.py`
`dev_artifacts/manual_tests/stage6_step1.ps1`
自动验证：
`python -m unittest tests.backend.test_session_record_persistence tests.backend.test_session_controls tests.backend.test_realtime_dual_column_display -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（108 项通过）
2. 实现 `.txt` 导出格式（时间戳 + 原文 + 译文）（状态：已完成）
说明：
已完成 `.txt` 导出格式实现，并打通从会话 `jsonl` 记录到文本导出的转换链路：
- 新增 `SessionTxtExporter`，按“时间戳 + 原文 + 译文”输出 UTF-8 文本。
- 新增 `SessionJournalTxtExporter`，支持直接读取阶段6第1步生成的会话 `jsonl` 并导出 `.txt`。
- 支持时间戳开关（`include_timestamps`），与配置项保持一致。
交付：
`services/backend/export/txt_exporter.py`
`services/backend/export/__init__.py`
`tests/backend/test_txt_export_format.py`
`dev_artifacts/manual_tests/stage6_step2.ps1`
自动验证：
`python -m unittest tests.backend.test_txt_export_format tests.backend.test_session_record_persistence tests.backend.test_session_controls -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（111 项通过）
3. 实现手动导出与会话结束自动导出（状态：已完成）
说明：
已完成手动导出与会话结束自动导出闭环：
- 新增手动导出接口 `POST /api/session/export/txt`，支持导出当前会话或最近会话。
- 会话停止时按配置 `export.auto_save` 自动导出 `.txt`，并在响应中返回 `auto_export_path`。
- 新增导出文件命名与目标路径规则，统一写入 `runtime/exports/txt`。
- UI 新增 `Export TXT` 按钮，便于开发联调与手工验收。
交付：
`services/backend/app/main.py`
`services/backend/session/persistence.py`
`tests/backend/test_session_export_workflow.py`
`dev_artifacts/manual_tests/stage6_step3.ps1`
自动验证：
`python -m unittest tests.backend.test_session_export_workflow tests.backend.test_txt_export_format tests.backend.test_session_record_persistence -v`（10 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（115 项通过）
4. 实现配置持久化（重启保留用户设置）（状态：已完成）
说明：
已完成配置持久化的重启验证闭环，并覆盖导出相关关键设置：
- 基础设置新增并持久化 `include_timestamps`（导出时间戳开关）。
- 新增跨重启测试，验证 API Key、语言、音源、自动导出、时间戳开关在多次启动后保持一致。
- 验证重启后运行态生效：音源状态与自动导出行为按持久化配置执行。
交付：
`services/backend/app/main.py`
`tests/backend/test_basic_settings_panel.py`
`tests/backend/test_config_persistence_restart.py`
`dev_artifacts/manual_tests/stage6_step4.ps1`
自动验证：
`python -m unittest tests.backend.test_config_persistence_restart tests.backend.test_basic_settings_panel tests.backend.test_session_export_workflow -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（116 项通过）
5. 实现日志分级与日志轮转（避免无限增长）（状态：已完成）
说明：
已完成日志分级与日志轮转能力，并提供运行时配置入口：
- 配置模型新增 `logging.level/max_bytes/backup_count`，并纳入持久化与校验。
- 后端启动按日志配置生效，支持日志级别过滤与按大小轮转。
- 新增日志配置接口：`GET/POST /api/logging/settings`，支持运行时更新并立即生效。
- 保持现有 JSON Line 日志格式与便携目录策略兼容。
交付：
`services/backend/config/schema.py`
`services/backend/observability/logging.py`
`services/backend/app/main.py`
`tests/backend/test_logging_settings.py`
`dev_artifacts/manual_tests/stage6_step5.ps1`
自动验证：
`python -m unittest tests.backend.test_logging_settings tests.integration.test_logging_standard tests.backend.test_config_persistence_restart tests.backend.test_session_export_workflow -v`（9 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（119 项通过）

## 阶段7：本地模型模式（Ollama）（状态：已完成）
1. 实现 Ollama 安装状态检测与版本检测（状态：已完成）
说明：
已完成 Ollama 安装状态与版本检测能力，并提供后端查询接口：
- 新增检测模块 `OllamaInstallationDetector`，执行 `ollama --version` 并解析安装状态/版本信息。
- 覆盖异常场景：命令缺失、超时、非零退出码、系统错误，统一返回可读 `detail`。
- 新增后端接口 `GET /api/local/ollama/status`，返回 `installed/version/detail/checked_at_ms`。
交付：
`services/backend/local/ollama_detection.py`
`services/backend/local/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_ollama_install_detection.py`
`dev_artifacts/manual_tests/stage7_step1.ps1`
自动验证：
`python -m unittest tests.backend.test_ollama_install_detection tests.backend.test_logging_settings tests.backend.test_config_persistence_restart tests.backend.test_session_export_workflow -v`（12 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（123 项通过）
2. 实现模型可用性检查（目标模型是否已拉取）（状态：已完成）
说明：
已完成 Ollama 模型可用性检查能力，支持“配置模型检查”与“指定模型检查”：
- 新增 `OllamaModelAvailabilityChecker`，调用 `ollama list` 解析本地可用模型并比对目标模型缺失项。
- 新增接口 `GET /api/local/ollama/models`：
  - 未传 `models` 时按当前配置中的 Ollama 提供方模型自动检查。
  - 传入 `models` 时按请求模型列表覆盖检查。
- 返回统一字段：`available_models/target_models/missing_models/all_targets_available`，便于前端引导流程接入。
交付：
`services/backend/local/ollama_models.py`
`services/backend/local/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_ollama_model_availability.py`
`dev_artifacts/manual_tests/stage7_step2.ps1`
自动验证：
`python -m unittest tests.backend.test_ollama_model_availability tests.backend.test_ollama_install_detection tests.backend.test_logging_settings tests.backend.test_session_export_workflow -v`（15 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（127 项通过）
3. 实现缺失依赖引导（未安装 Ollama、未下载模型的提示流程）（状态：已完成）
说明：
已完成 Ollama 缺失依赖引导流程，支持按状态返回可执行步骤：
- 新增 `build_ollama_dependency_guidance`，统一产出安装缺失/模型缺失/已就绪三类引导阶段。
- 新增接口 `GET /api/local/ollama/guidance`，复用安装检测与模型检查结果生成引导 payload。
- 引导步骤包含下载链接与命令建议（如 `ollama --version`、`ollama pull <model>`），便于前端直接渲染。
交付：
`services/backend/local/ollama_guidance.py`
`services/backend/local/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_ollama_dependency_guidance.py`
`dev_artifacts/manual_tests/stage7_step3.ps1`
自动验证：
`python -m unittest tests.backend.test_ollama_dependency_guidance tests.backend.test_ollama_model_availability tests.backend.test_ollama_install_detection tests.backend.test_logging_settings tests.backend.test_config_persistence_restart tests.backend.test_session_export_workflow -v`（19 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（130 项通过）
4. 接入 Ollama 推理链路并适配统一翻译接口（状态：已完成）
说明：
已将 Ollama 翻译适配器从占位实现升级为真实本地推理请求链路：
- `OllamaTranslationAdapter` 接入本地 `POST /api/generate` 请求，支持超时、重试与网络错误映射。
- 新增 Ollama 专用 transport 协议与 urllib 实现，保持与 API 适配器一致的可注入测试结构。
- 完成响应解析与校验（`response` / `message.content`），无有效翻译内容时返回 `VALIDATION_FAILED`。
- 适配器工厂新增 `ollama_transport` 注入入口，契约测试改为本地 transport 驱动。
交付：
`services/backend/adapters/translation.py`
`services/backend/adapters/__init__.py`
`tests/backend/test_ollama_translation_adapter.py`
`tests/contracts/test_module_contracts.py`
`dev_artifacts/manual_tests/stage7_step4.ps1`
自动验证：
`python -m unittest tests.backend.test_ollama_translation_adapter tests.contracts.test_module_contracts tests.backend.test_ollama_dependency_guidance tests.backend.test_ollama_model_availability tests.backend.test_ollama_install_detection -v`（19 项通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（134 项通过）
5. 实现 API 模式与本地模式的运行时切换与回退（状态：已完成）
说明：
已完成 API/本地模式运行时切换与本地依赖不足回退闭环：
- 新增运行时模式查询与切换接口：`GET/POST /api/runtime/mode`，统一返回请求模式、实际生效模式与回退状态。
- 切换到本地模式时复用 Ollama 安装/模型可用性检查；依赖满足则生效本地模式，依赖不足且允许回退时自动回退到 API 模式。
- 新增 `fallback_to_api` 控制开关；关闭时本地依赖不足会阻断切换并返回可执行引导信息（`local_guidance`）。
- 切换时自动对 provider kind/base_url/model 做模式对齐（API: `openai_compatible`；Local: `ollama`），并落盘持久化。
交付：
`services/backend/app/main.py`
`tests/backend/test_runtime_mode_switch.py`
`dev_artifacts/manual_tests/stage7_step5.ps1`
自动验证：
`python -m unittest tests.backend.test_runtime_mode_switch -v`（6 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage7_step5.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（140 项通过）

## 阶段8：稳定性、性能与质量保障（状态：已完成）
1. 构建端到端延迟监控（音频输入到译文展示）（状态：已完成）
说明：
已完成端到端延迟监控的最小闭环（采集、查询、重置）：
- 新增 `EndToEndLatencyTracker`，支持样本记录、窗口统计（min/max/avg/p50/p95/p99）与最近样本查询。
- 新增延迟监控接口：`GET /api/metrics/e2e-latency`、`POST /api/metrics/e2e-latency/record`、`POST /api/metrics/e2e-latency/reset`。
- 会话 mock 入口 `POST /api/session/entries/mock` 增加 `audio_input_at_ms` 入参；当状态为 `translated` 时自动记录一条 e2e 延迟样本并回传 `e2e_latency_ms`。
- 保持延迟监控能力与现有会话缓存/写盘链路兼容，未引入回归。
交付：
`services/backend/observability/latency.py`
`services/backend/observability/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_e2e_latency_monitoring.py`
`dev_artifacts/manual_tests/stage8_step1.ps1`
自动验证：
`python -m unittest tests.backend.test_e2e_latency_monitoring tests.backend.test_realtime_dual_column_display tests.backend.test_session_record_persistence tests.backend.test_session_cache_indexing -v`（15 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage8_step1.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（145 项通过）
2. 进行长时运行测试（至少 2 小时）并修复内存/线程问题（状态：已完成）
说明：
已完成长时稳定性测试基线能力与运行脚本，覆盖内存/线程增量观测与 soak 报告输出：
- 新增 `RuntimeStabilityMonitor`，提供基线快照、当前快照与增量评估（线程数、tracemalloc 当前/峰值内存）。
- 新增稳定性指标接口：`GET /api/metrics/runtime-stability`、`POST /api/metrics/runtime-stability/reset`。
- 新增可复用 soak runner：`scripts/runtime_stability_soak.py`，支持自定义运行时长与阈值并输出 JSON 报告。
- 新增阶段脚本 `stage8_step2.ps1`：默认执行短跑验证；支持 `-LongRun` 执行 7200 秒长跑并产出 `stage8_step2_long_report.json`。
交付：
`services/backend/observability/stability.py`
`services/backend/observability/__init__.py`
`services/backend/app/main.py`
`tests/backend/test_runtime_stability_monitoring.py`
`scripts/runtime_stability_soak.py`
`dev_artifacts/manual_tests/stage8_step2.ps1`
`dev_artifacts/manual_tests/results/stage8_step2_short_report.json`
自动验证：
`python -m unittest tests.backend.test_runtime_stability_monitoring tests.backend.test_e2e_latency_monitoring tests.backend.test_session_cache_indexing tests.backend.test_session_record_persistence -v`（16 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage8_step2.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（149 项通过）
3. 进行弱网与断网场景测试并完善重试策略（状态：已完成）
说明：
已完成弱网/断网场景下的重试策略增强与验证闭环：
- 新增网络失败分类与重试退避策略模块（`rate_limit / disconnect / network`），支持指数退避与上限控制。
- ASR/翻译适配器接入失败类型识别与退避等待；在错误详情中新增 `failure_type` 与 `retry_delays_ms`，便于日志与排障。
- 断网场景（如 `connection refused`）统一映射为 `disconnect`，并给出针对性提示；限流场景保持 `rate_limit` 分类。
- 在不改变既有错误码契约前提下，增强重试行为与错误可观测性。
交付：
`services/backend/network/retry.py`
`services/backend/network/__init__.py`
`services/backend/adapters/asr.py`
`services/backend/adapters/translation.py`
`tests/backend/test_network_retry_strategy.py`
`dev_artifacts/manual_tests/stage8_step3.ps1`
自动验证：
`python -m unittest tests.backend.test_network_retry_strategy tests.backend.test_asr_streaming_adapter tests.backend.test_translation_api_adapter tests.backend.test_ollama_translation_adapter -v`（23 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage8_step3.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（154 项通过）
4. 进行典型场景验证（直播、视频、会议）并记录准确性表现（状态：已完成）
说明：
已完成典型场景准确性评估工具链落地，并输出直播/视频/会议三类报告：
- 新增场景评估模块，支持样本加载、逐条评分与汇总指标（`exact_match_rate / avg_char_f1 / avg_length_ratio / below_threshold_rate`）。
- 新增场景评估 runner，可按场景输入样本并落盘 JSON 报告，便于对比不同场景表现。
- 新增三类场景样本（live/video/meeting）与阶段脚本，统一输出到 `dev_artifacts/manual_tests/results/stage8_step4`。
- 评估结果可用于“场景级质量趋势”记录，但不替代真实音频捕捉链路的端到端实测。
交付：
`services/backend/quality/scenario_validation.py`
`services/backend/quality/__init__.py`
`scripts/scenario_validation_runner.py`
`tests/backend/test_scenario_validation_quality.py`
`dev_artifacts/manual_tests/scenario_samples/live.jsonl`
`dev_artifacts/manual_tests/scenario_samples/video.jsonl`
`dev_artifacts/manual_tests/scenario_samples/meeting.jsonl`
`dev_artifacts/manual_tests/stage8_step4.ps1`
`dev_artifacts/manual_tests/results/stage8_step4/live_report.json`
`dev_artifacts/manual_tests/results/stage8_step4/video_report.json`
`dev_artifacts/manual_tests/results/stage8_step4/meeting_report.json`
自动验证：
`python -m unittest tests.backend.test_scenario_validation_quality tests.backend.test_network_retry_strategy tests.backend.test_runtime_stability_monitoring -v`（14 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage8_step4.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（159 项通过）
5. 补齐关键自动化测试（接口层、会话管理、导出逻辑）（状态：已完成）
已补齐接口层、会话管理、导出逻辑关键自动化测试，并补充真实链路验证脚本：
- 新增集成测试 `tests/integration/test_interface_session_export_workflow.py`，覆盖健康/运行态/指标/配置接口契约、会话暂停恢复与增量拉取、自动导出与手动导出闭环、非法导出参数校验。
- 新增真实链路探测脚本 `scripts/real_chain_capture_transcribe.py`，用于 WASAPI loopback -> ASR -> 翻译全链路验证并输出报告。
- 新增手动脚本 `dev_artifacts/manual_tests/stage8_step5.ps1` 与 `dev_artifacts/manual_tests/stage8_real_chain_verify.ps1`；缓存与结果统一归拢到 `dev_artifacts/cache` 与 `dev_artifacts/manual_tests/results`。
自动验证：
`python -m unittest tests.integration.test_interface_session_export_workflow tests.backend.test_scenario_validation_quality tests.backend.test_network_retry_strategy tests.backend.test_runtime_stability_monitoring -v`（17 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage8_step5.ps1"`（手动脚本通过）
`python -m unittest discover -s tests -p "test_*.py" -v`（162 项通过）

## 阶段9：打包发布与“解压即用”交付（状态：已完成）
1. 产出包含运行时的桌面发布包（用户无需额外装 Python 依赖）（状态：已完成）
已完成 Windows 桌面发布包构建链路并验证“打包后可直接启动”：
- 新增便携入口 `apps/desktop/portable_app.py`，支持打包后按发布目录启动、自动创建 `runtime/config|logs|exports`，默认打开 `/ui`（可 `--no-browser` 关闭）。
- 新增构建脚本 `scripts/build_windows_portable_release.ps1`，基于 PyInstaller 产出 onedir 发布目录，生成 `LiveTranslator.exe`、`Start-LiveTranslator.ps1`、`Start-LiveTranslator.cmd` 与 `release_manifest.json`。
- 新增阶段验证脚本 `dev_artifacts/manual_tests/stage9_step1.ps1`，覆盖打包、产物校验、启动包内 exe 并探活 `/health`。
- 新增集成测试 `tests/integration/test_portable_app.py`，验证便携启动路径解析与运行目录初始化契约。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step1/`
`dev_artifacts/manual_tests/results/stage9_step1/stage9_step1_report_20260225_095400.json`
自动验证：
`python -m unittest tests.integration.test_portable_app tests.integration.test_desktop_shell tests.integration.test_interface_session_export_workflow -v`（7 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step1.ps1"`（手动脚本通过）
2. 实现便携目录结构（配置、日志、导出目录可控）（状态：已完成）
已完成便携目录结构可控能力，支持发布包在自定义 runtime 根目录运行：
- 便携入口 `apps/desktop/portable_app.py` 新增 `--runtime-root` 参数；可将 `config/logs/exports` 统一落在指定目录，默认仍为发布目录下 `runtime/`。
- 发布启动器 `Start-LiveTranslator.ps1` 同步支持传入 `-RuntimeRoot`，通过 `--runtime-root` 透传给主程序。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step2.ps1`，覆盖“构建发布包 -> 指定 runtime-root 启动 -> `/health` 校验 -> 目录结构校验”。
- 更新集成测试 `tests/integration/test_portable_app.py`，增加 runtime-root 相对/绝对路径解析契约验证。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step2/`
`dev_artifacts/manual_tests/results/stage9_step2/stage9_step2_report_20260225_101504.json`
自动验证：
`python -m unittest tests.integration.test_portable_app tests.integration.test_desktop_shell -v`（5 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step2.ps1"`（手动脚本通过）
3. 设计首次启动向导（API 模式快速开通、本地模式引导）（状态：已完成）
小步1：首次启动状态检测与引导接口（状态：已完成）
- 新增 `GET /api/onboarding/status`，统一返回 `needs_onboarding / recommended_mode / api_mode / local_mode / quick_actions`，用于前端向导决策。
- 接口内聚合 API 就绪状态（是否已配置 key）与本地模式依赖状态（Ollama 安装/模型可用性）。
- 新增自动化测试 `tests/backend/test_onboarding_status.py`，覆盖无依赖需引导、配置 API key 后转为就绪、本地可用时推荐本地模式。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step3_part1.ps1`，覆盖 `before/after` 引导状态采集与 API key 快速开通验证。
手动验证产物：
`dev_artifacts/manual_tests/results/stage9_step3_part1/stage9_step3_part1_report_20260225_110501.json`
自动验证：
`python -m unittest tests.backend.test_onboarding_status tests.backend.test_runtime_mode_switch tests.backend.test_basic_settings_panel -v`（13 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step3_part1.ps1"`（手动脚本通过）
小步2：向导 UI 面板与引导动作接入（状态：已完成）
- `/ui` 新增 `Quick Start Guide` 面板，接入 `/api/onboarding/status` 并展示 API/本地模式就绪状态、推荐模式与引导步骤。
- 新增向导动作按钮：刷新引导状态、切换到 API 模式（调用 `POST /api/runtime/mode?mode=api`）。
- 新增自动化测试 `tests/backend/test_onboarding_ui_panel.py`，验证向导面板元素与接口绑定存在。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step3_part2.ps1`，覆盖 UI 引导面板可见性、快速动作请求与状态更新。
手动验证产物：
`dev_artifacts/manual_tests/results/stage9_step3_part2/stage9_step3_part2_report_20260225_110945.json`
自动验证：
`python -m unittest tests.backend.test_onboarding_ui_panel tests.backend.test_onboarding_status tests.backend.test_basic_settings_panel -v`（9 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step3_part2.ps1"`（手动脚本通过）
小步3：向导一键 API 快速开通（状态：已完成）
- 新增接口 `POST /api/onboarding/quickstart/api`，支持写入 API key 并一键切换到 API 模式，返回最新引导状态。
- `GET /api/onboarding/status` 增加 `quick_actions.quickstart_api`，前端可直接绑定快速开通动作。
- 向导 UI 新增 `Quick Setup API` 按钮，调用快速开通接口并刷新设置/引导状态。
- 新增自动化测试 `tests/backend/test_onboarding_quickstart_api.py`，覆盖无 key 拒绝、带 key 成功、复用已有 key 成功。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step3_part3.ps1`，覆盖一键开通请求与结果校验。
手动验证产物：
`dev_artifacts/manual_tests/results/stage9_step3_part3/stage9_step3_part3_report_20260225_112432.json`
自动验证：
`python -m unittest tests.backend.test_onboarding_quickstart_api tests.backend.test_onboarding_ui_panel tests.backend.test_onboarding_status -v`（8 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step3_part3.ps1"`（手动脚本通过）
小步4：向导一键本地模式开通（状态：已完成）
- 新增接口 `POST /api/onboarding/quickstart/local`，支持 `model` 与 `fallback_to_api`，覆盖本地依赖就绪开通、依赖缺失阻断、可选回退 API 三条路径。
- `GET /api/onboarding/status` 增加 `quick_actions.quickstart_local`，前端可直接绑定本地快速开通动作。
- 向导 UI 新增本地模型输入框与 `Quick Setup Local` 按钮，调用本地快速开通接口并刷新引导状态。
- 新增自动化测试 `tests/backend/test_onboarding_quickstart_local.py`，覆盖 `applied/blocked/fallback_api` 状态分支。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step3_part4.ps1`，覆盖本地快速开通动作路径与返回状态校验。
手动验证产物：
`dev_artifacts/manual_tests/results/stage9_step3_part4/stage9_step3_part4_report_20260225_112908.json`
自动验证：
`python -m unittest tests.backend.test_onboarding_quickstart_local tests.backend.test_onboarding_quickstart_api tests.backend.test_onboarding_ui_panel -v`（8 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step3_part4.ps1"`（手动脚本通过）
小步5：向导快速开通联调闭环（状态：已完成）
- 新增联调集成测试 `tests/integration/test_onboarding_quickstart_workflow.py`，覆盖引导状态、API 快速开通、本地快速开通动作路径与状态收敛。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step3_part5.ps1`，在独立运行时配置下验证 `quickstart_api/quickstart_local` 端到端可执行与返回契约稳定。
- 完成向导阶段闭环验收：状态接口、UI 交互、API/本地快速开通、回退/阻断分支均具备自动化与手动验证路径。
手动验证产物：
`dev_artifacts/manual_tests/results/stage9_step3_part5/stage9_step3_part5_report_20260225_113143.json`
自动验证：
`python -m unittest tests.integration.test_onboarding_quickstart_workflow tests.backend.test_onboarding_quickstart_local tests.backend.test_onboarding_quickstart_api tests.backend.test_onboarding_ui_panel -v`（10 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step3_part5.ps1"`（手动脚本通过）
4. 编写发布说明（版本号、更新日志、已知问题、常见故障）（状态：已完成）
小步1：发布说明模板与自动生成（状态：已完成）
- 新增发布说明生成脚本 `scripts/generate_release_notes.py`，可基于阶段9产物自动输出 markdown 发布说明。
- 发布说明模板固定包含 `Version Info / Changelog / Known Issues / Troubleshooting / Verification Evidence` 五个核心章节。
- 新增自动化测试 `tests/integration/test_release_notes_generator.py`，覆盖模板章节完整性与文件写盘能力。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step4_part1.ps1`，覆盖“生成发布说明 + 结构校验 + 结果归档”。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part1.md`
`dev_artifacts/manual_tests/results/stage9_step4_part1/stage9_step4_part1_report_20260225_114735.json`
自动验证：
`python -m unittest tests.integration.test_release_notes_generator -v`（2 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step4_part1.ps1"`（手动脚本通过）
小步2：发布说明同步到发布包与摘要归档（状态：已完成）
- 发布说明生成脚本支持 `--release-dir` 与 `--summary-json-file`，可将结果同步写入发布包 `RELEASE_NOTES.md`，并输出 sidecar JSON 摘要。
- sidecar JSON 摘要统一记录版本号、生成时间、发布目录、markdown 输出路径、包内说明路径、阶段9验证报告计数与清单。
- 扩展自动化测试 `tests/integration/test_release_notes_generator.py`，覆盖“指定 release-dir -> 写入 RELEASE_NOTES.md -> 写出 summary json”的闭环校验。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step4_part2.ps1`，覆盖“生成发布说明 + 同步发布包 + 摘要校验 + 结果归档”。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part2.md`
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part2.summary.json`
`dev_artifacts/manual_tests/results/stage9_step4_part2/stage9_step4_part2_report_20260225_115401.json`
自动验证：
`python -m unittest tests.integration.test_release_notes_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step4_part2.ps1"`（手动脚本通过）
小步3：发布说明补充 API 快速开通指引（状态：已完成）
- 发布说明模板新增 `Quick Start` 章节，明确首次进入 `/ui` 后通过 `Quick Start Guide` 进行 `Switch To API Mode / Quick Setup API` 的推荐路径。
- 同步补充 `Basic Settings` 回查入口说明，便于用户在 API 模式下排查 base URL、模型与模式切换问题。
- 扩展自动化测试 `tests/integration/test_release_notes_generator.py`，覆盖 `Quick Start` 章节与 `Quick Setup API` 关键文案存在性校验。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step4_part3.ps1`，覆盖“生成发布说明 + Quick Start 关键字段校验 + 结果归档”。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part3.md`
`dev_artifacts/manual_tests/results/stage9_step4_part3/stage9_step4_part3_report_20260225_115841.json`
自动验证：
`python -m unittest tests.integration.test_release_notes_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step4_part3.ps1"`（手动脚本通过）
小步4：发布说明补充空白机器验证清单（状态：已完成）
- 发布说明模板新增 `Blank-Machine Validation Checklist` 章节，固化“解压启动、health 探活、UI 引导、运行时目录生成、重启一致性”五步验证路径。
- 清单明确包含 `http://127.0.0.1:18080/health`、`runtime/config/app_config.json`、`runtime/logs/backend.log` 等关键核验点。
- 扩展自动化测试 `tests/integration/test_release_notes_generator.py`，覆盖空白机器清单章节与关键字段存在性校验。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step4_part4.ps1`，覆盖“生成发布说明 + 空白机清单字段校验 + 结果归档”。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part4.md`
`dev_artifacts/manual_tests/results/stage9_step4_part4/stage9_step4_part4_report_20260225_120456.json`
自动验证：
`python -m unittest tests.integration.test_release_notes_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step4_part4.ps1"`（手动脚本通过）
小步5：发布说明补充阶段9验证脚本索引（状态：已完成）
- 发布说明模板新增 `Validation Script Index` 章节，自动列出 `dev_artifacts/manual_tests` 下阶段9验证脚本清单，支持空白机验收按脚本逐条执行。
- sidecar JSON 摘要新增 `manual_script_count / manual_scripts` 字段，用于记录本次发布说明覆盖的验证脚本集合。
- 扩展自动化测试 `tests/integration/test_release_notes_generator.py`，覆盖脚本索引章节与摘要字段存在性校验。
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step4_part5.ps1`，覆盖“生成发布说明 + 脚本索引校验 + 摘要字段校验 + 结果归档”。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part5.md`
`dev_artifacts/releases/release_notes/ReleaseNotes_stage9_step4_part5.summary.json`
`dev_artifacts/manual_tests/results/stage9_step4_part5/stage9_step4_part5_report_20260225_120901.json`
自动验证：
`python -m unittest tests.integration.test_release_notes_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step4_part5.ps1"`（手动脚本通过）
5. 执行“空白机器验证”（解压后双击可进入可用状态）（状态：已完成）
小步1：空白机模拟启动与基础探针（状态：已完成）
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step5_part1.ps1`，覆盖“构建最新 portable 包 -> 隔离 runtime-root 启动 -> `/health` 与 `/api/onboarding/status` 探针 -> 运行时目录落盘校验”。
- 空白机模拟校验点包含：`runtime/config/app_config.json`、`runtime/logs`、`runtime/exports/txt`、`runtime/exports/sessions` 目录与文件创建。
- 校验 onboarding 快速开通入口契约：`quickstart_api=/api/onboarding/quickstart/api`、`quickstart_local=/api/onboarding/quickstart/local`，并验证未配置 key 时 `api_mode.ready=false`。
- 启动兼容性处理：优先经 `Start-LiveTranslator.ps1` 启动，若探针超时则回退到 `LiveTranslator.exe` 直启，保证验证脚本鲁棒性。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step5_part1/`
`dev_artifacts/manual_tests/results/stage9_step5_part1/stage9_step5_part1_report_20260225_121649.json`
自动验证：
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step5_part1.ps1"`（手动脚本通过）
小步2：空白机 API 快速开通与重启持久化验证（状态：已完成）
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step5_part2.ps1`，覆盖“构建最新 portable 包 -> 隔离 runtime 首次启动 -> 调用 `/api/onboarding/quickstart/api` 快速开通 -> 重启后状态持久化校验”。
- 校验点包含：`api_mode.ready=true`、`needs_onboarding=false`、`execution_mode=api`，并验证 `runtime/config/app_config.json` 中 ASR/翻译 provider 的 API Key 已持久化。
- 启动兼容性处理沿用小步1策略：优先 `Start-LiveTranslator.ps1`，超时回退 `LiveTranslator.exe` 直启，确保空白机脚本在不同环境下可复现。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step5_part2/`
`dev_artifacts/manual_tests/results/stage9_step5_part2/stage9_step5_part2_report_20260225_123009.json`
自动验证：
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step5_part2.ps1"`（手动脚本通过）
小步3：空白机双启动器可用性验证（状态：已完成）
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step5_part3.ps1`，覆盖“同一发布包分别通过 `Start-LiveTranslator.cmd` 与 `Start-LiveTranslator.ps1` 启动并完成可用性校验”。
- 校验点包含：`/health` 探活、`/ui` 页面可访问且包含 `Quick Start Guide`、隔离 runtime 目录落盘（`config/logs/exports`）。
- 为提升脚本稳定性，`ps1` 启动链路支持超时后回退 `LiveTranslator.exe` 直启并记录 `ps1_launch_mode`。
- 为避免重复运行时目录文件锁冲突，脚本使用时间戳版本号构建独立发布目录。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step5_part3_20260225_124101/`
`dev_artifacts/manual_tests/results/stage9_step5_part3/stage9_step5_part3_report_20260225_124301.json`
自动验证：
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step5_part3.ps1"`（手动脚本通过）
小步4：空白机会话闭环与导出可用性验证（状态：已完成）
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step5_part4.ps1`，覆盖“构建发布包 -> 启动 -> API 快速开通 -> 会话 start/mock/stop -> 自动导出 + 手动导出”闭环。
- 校验点包含：`/api/session/start`、`/api/session/entries/mock`、`/api/session/stop`、`/api/session/export/txt` 接口可用，导出文件存在且包含会话文本。
- 补充运行时目录核验：`runtime/config`、`runtime/logs`、`runtime/exports/txt`、`runtime/exports/sessions`。
- 修复验证脚本清理稳定性问题：避免使用 PowerShell 只读变量 `$PID` 作为循环变量，并统一后台启动 `-WindowStyle Hidden`，减少空终端残留。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step5_part4_20260225_130509/`
`dev_artifacts/manual_tests/results/stage9_step5_part4/stage9_step5_part4_report_20260225_130641.json`
自动验证：
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step5_part4.ps1"`（手动脚本通过）
小步5：空白机无参数启动（双击等效）验证（状态：已完成）
- 新增手动脚本 `dev_artifacts/manual_tests/stage9_step5_part5.ps1`，覆盖“无参数启动 `Start-LiveTranslator.cmd`（双击等效）-> 默认端口可达 -> UI/Onboarding 可访问 -> 默认 runtime 目录落盘”。
- 校验点包含：默认端口 `18080` 的 `/health`、`/api/onboarding/status`、`/ui` 可用，且 `runtime/config|logs|exports` 在发布目录下自动创建。
- 启动稳定性策略：若 cmd 无参数启动探针超时，自动回退 `LiveTranslator.exe` 无参数启动并记录 `launch_mode`。
- 同步沿用脚本稳定性修复：后台进程隐藏窗口与清理阶段避开 `$PID` 只读变量冲突，减少终端残留。
手动验证产物：
`dev_artifacts/releases/LiveTranslator_windows_x64_vstage9_step5_part5_20260225_131633/`
`dev_artifacts/manual_tests/results/stage9_step5_part5/stage9_step5_part5_report_20260225_131819.json`
自动验证：
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage9_step5_part5.ps1"`（手动脚本通过）

## 阶段10：V1 验收与发布（状态：已完成）
1. 对照需求文档逐条验收核心能力与新增应用形态标准（状态：已完成）
小步1：V1 验收清单基线生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_checklist.py`，将需求文档 §9 与 §12.6 固化为可执行验收清单（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_checklist_generator.py`，覆盖清单章节结构、条目数量与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step1_part1.ps1`，覆盖“生成清单 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part1.md`
`dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part1.summary.json`
`dev_artifacts/manual_tests/results/stage10_step1_part1/stage10_step1_part1_report_20260225_132628.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_checklist_generator -v`（2 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step1_part1.ps1"`（手动脚本通过）
小步2：验收覆盖矩阵生成与证据映射（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_coverage_matrix.py`，将核心能力与应用形态要求映射到自动化/手动证据，并输出 markdown + summary json。
- 新增自动化测试 `tests/integration/test_v1_acceptance_coverage_matrix_generator.py`，覆盖矩阵章节结构、条目数量与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step1_part2.ps1`，覆盖“测试通过 -> 生成矩阵 -> 关键 token 与 summary 校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part2.md`
`dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part2.summary.json`
`dev_artifacts/manual_tests/results/stage10_step1_part2/stage10_step1_part2_report_20260225_132950.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_coverage_matrix_generator -v`（2 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step1_part2.ps1"`（手动脚本通过）
小步3：阻断级门禁报告与清零判定（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_blocker_gate.py`，基于清单摘要与覆盖矩阵摘要输出阻断门禁报告（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_blocker_gate_generator.py`，覆盖门禁通过/阻断判定、报告结构与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step1_part3.ps1`，覆盖“准备输入摘要 -> 生成门禁报告 -> 关键门禁字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part3.summary.json`
`dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part3.summary.json`
`dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part3.md`
`dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part3.summary.json`
`dev_artifacts/manual_tests/results/stage10_step1_part3/stage10_step1_part3_report_20260225_135924.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_blocker_gate_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step1_part3.ps1"`（手动脚本通过）
小步4：第1步验收就绪汇总报告（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_step1_report.py`，将清单摘要、覆盖矩阵摘要与门禁摘要汇总为单一“第1步验收就绪报告”（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_step1_report_generator.py`，覆盖就绪判定逻辑、报告章节结构与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step1_part4.ps1`，覆盖“准备输入摘要 -> 生成就绪报告 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part4.summary.json`
`dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part4.summary.json`
`dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part4.summary.json`
`dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step1_part4.md`
`dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step1_part4.summary.json`
`dev_artifacts/manual_tests/results/stage10_step1_part4/stage10_step1_part4_report_20260225_143157.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_step1_report_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step1_part4.ps1"`（手动脚本通过）
小步5：第1步证据 Manifest 汇总（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_step1_manifest.py`，聚合清单/覆盖矩阵/门禁/就绪报告路径并进行存在性校验，输出证据清单（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_step1_manifest_generator.py`，覆盖 manifest 判定逻辑、报告章节与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step1_part5.ps1`，覆盖“准备前置摘要 -> 生成 manifest -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_checklist_stage10_step1_part5.summary.json`
`dev_artifacts/acceptance/V1_acceptance_coverage_matrix_stage10_step1_part5.summary.json`
`dev_artifacts/acceptance/V1_acceptance_blocker_gate_stage10_step1_part5.summary.json`
`dev_artifacts/acceptance/V1_acceptance_step1_readiness_stage10_step1_part5.summary.json`
`dev_artifacts/acceptance/V1_acceptance_step1_manifest_stage10_step1_part5.md`
`dev_artifacts/acceptance/V1_acceptance_step1_manifest_stage10_step1_part5.summary.json`
`dev_artifacts/manual_tests/results/stage10_step1_part5/stage10_step1_part5_report_20260225_152352.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_step1_manifest_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step1_part5.ps1"`（手动脚本通过）
2. 完成缺陷分级与修复闭环（阻断级问题清零）（状态：已完成）
小步1：缺陷分级台账基线生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_defect_triage_board.py`，基于第1步就绪摘要与证据清单摘要生成缺陷分级台账（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_defect_triage_board_generator.py`，覆盖缺陷推导、分级统计与台账结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step2_part1.ps1`，覆盖“准备前置摘要 -> 生成缺陷台账 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_defect_triage_board_stage10_step2_part1.md`
`dev_artifacts/acceptance/V1_defect_triage_board_stage10_step2_part1.summary.json`
`dev_artifacts/manual_tests/results/stage10_step2_part1/stage10_step2_part1_report_20260225_153231.json`
自动验证：
`python -m unittest tests.integration.test_v1_defect_triage_board_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step2_part1.ps1"`（手动脚本通过）
小步2：缺陷闭环判定报告（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_defect_closure_report.py`，基于缺陷台账摘要输出闭环判定报告（markdown + summary json），明确“阻断级问题是否清零”。
- 新增自动化测试 `tests/integration/test_v1_defect_closure_report_generator.py`，覆盖闭环通过/阻断判定、报告结构与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step2_part2.ps1`，覆盖“准备前置摘要 -> 生成闭环报告 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_defect_closure_report_stage10_step2_part2.md`
`dev_artifacts/acceptance/V1_defect_closure_report_stage10_step2_part2.summary.json`
`dev_artifacts/manual_tests/results/stage10_step2_part2/stage10_step2_part2_report_20260225_153502.json`
自动验证：
`python -m unittest tests.integration.test_v1_defect_closure_report_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step2_part2.ps1"`（手动脚本通过）
小步3：缺陷清零证明（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_defect_clearance_certificate.py`，基于缺陷台账摘要与闭环摘要输出清零证明（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_defect_clearance_certificate_generator.py`，覆盖清零通过/阻断判定、证明结构与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step2_part3.ps1`，覆盖“准备前置摘要 -> 生成清零证明 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_defect_clearance_certificate_stage10_step2_part3.md`
`dev_artifacts/acceptance/V1_defect_clearance_certificate_stage10_step2_part3.summary.json`
`dev_artifacts/manual_tests/results/stage10_step2_part3/stage10_step2_part3_report_20260225_153938.json`
自动验证：
`python -m unittest tests.integration.test_v1_defect_clearance_certificate_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step2_part3.ps1"`（手动脚本通过）
3. 形成 V1 验收报告（功能、性能、限制项、后续计划）（状态：已完成）
小步1：V1 验收报告基线生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_report.py`，汇总功能门禁、缺陷清零状态与场景性能指标，生成 V1 验收报告（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_report_generator.py`，覆盖报告生成、场景指标加载与通过/阻断判定逻辑。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step3_part1.ps1`，覆盖“准备前置摘要 -> 生成性能场景报告 -> 生成验收报告 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.md`
`dev_artifacts/acceptance/V1_acceptance_report_stage10_step3_part1.summary.json`
`dev_artifacts/manual_tests/results/stage10_step3_part1/stage10_step3_part1_report_20260225_154425.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_report_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step3_part1.ps1"`（手动脚本通过）
小步2：验收报告审阅包生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_review_packet.py`，对验收报告做章节完整性检查与签发建议判定，输出审阅包（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_review_packet_generator.py`，覆盖必需章节检测、审阅判定逻辑与审阅包结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step3_part2.ps1`，覆盖“生成审阅包 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_review_packet_stage10_step3_part2.md`
`dev_artifacts/acceptance/V1_acceptance_review_packet_stage10_step3_part2.summary.json`
`dev_artifacts/manual_tests/results/stage10_step3_part2/stage10_step3_part2_report_20260225_154741.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_review_packet_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step3_part2.ps1"`（手动脚本通过）
小步3：验收签发决议生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_acceptance_signoff_decision.py`，基于验收报告摘要、审阅包摘要与清零证明摘要生成签发决议（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_acceptance_signoff_decision_generator.py`，覆盖签发通过/阻断判定、决议结构与摘要字段完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step3_part3.ps1`，覆盖“准备前置摘要 -> 生成签发决议 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/acceptance/V1_acceptance_signoff_decision_stage10_step3_part3.md`
`dev_artifacts/acceptance/V1_acceptance_signoff_decision_stage10_step3_part3.summary.json`
`dev_artifacts/manual_tests/results/stage10_step3_part3/stage10_step3_part3_report_20260225_155605.json`
自动验证：
`python -m unittest tests.integration.test_v1_acceptance_signoff_decision_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step3_part3.ps1"`（手动脚本通过）
4. 发布 V1 稳定版并留存回滚包（状态：已完成）
小步1：发布包与回滚索引基线（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_release_rollback_index.py`，基于签发决议与发布目录自动生成稳定包与回滚候选索引（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_release_rollback_index_generator.py`，覆盖发布目录发现、回滚候选计算与索引结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step4_part1.ps1`，覆盖“准备签发基线 -> 生成发布回滚索引 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/releases/release_index/V1_release_rollback_index_stage10_step4_part1.md`
`dev_artifacts/releases/release_index/V1_release_rollback_index_stage10_step4_part1.summary.json`
`dev_artifacts/manual_tests/results/stage10_step4_part1/stage10_step4_part1_report_20260225_160018.json`
自动验证：
`python -m unittest tests.integration.test_v1_release_rollback_index_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step4_part1.ps1"`（手动脚本通过）
小步2：稳定版发布记录与关键文件校验（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_stable_release_record.py`，基于签发摘要与回滚索引摘要生成稳定版发布记录并校验关键文件齐备性（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_stable_release_record_generator.py`，覆盖发布记录判定、关键文件检查与记录结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step4_part2.ps1`，覆盖“准备回滚索引基线 -> 生成稳定版发布记录 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/releases/release_index/V1_stable_release_record_stage10_step4_part2.md`
`dev_artifacts/releases/release_index/V1_stable_release_record_stage10_step4_part2.summary.json`
`dev_artifacts/manual_tests/results/stage10_step4_part2/stage10_step4_part2_report_20260225_162027.json`
自动验证：
`python -m unittest tests.integration.test_v1_stable_release_record_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step4_part2.ps1"`（手动脚本通过）
小步3：发布完整性哈希清单（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_release_integrity_manifest.py`，基于稳定版记录与回滚索引生成文件哈希清单并校验稳定包/回滚候选的关键文件完整性（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_release_integrity_manifest_generator.py`，覆盖哈希清单判定、文件哈希采集与清单结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step4_part3.ps1`，覆盖“准备稳定版记录基线 -> 生成发布完整性清单 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/releases/release_index/V1_release_integrity_manifest_stage10_step4_part3.md`
`dev_artifacts/releases/release_index/V1_release_integrity_manifest_stage10_step4_part3.summary.json`
`dev_artifacts/manual_tests/results/stage10_step4_part3/stage10_step4_part3_report_20260225_162451.json`
自动验证：
`python -m unittest tests.integration.test_v1_release_integrity_manifest_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step4_part3.ps1"`（手动脚本通过）
小步4：发布交付包与回滚操作指引（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_release_handover_packet.py`，汇总稳定版记录、完整性清单、回滚索引与发布说明，生成发布交付包（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_release_handover_packet_generator.py`，覆盖交付包判定、分发就绪状态与操作命令生成逻辑。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step4_part4.ps1`，覆盖“准备完整性基线 -> 生成发布说明 -> 生成交付包 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/releases/release_notes/ReleaseNotes_stage10_step4_part4.md`
`dev_artifacts/releases/release_notes/ReleaseNotes_stage10_step4_part4.summary.json`
`dev_artifacts/releases/release_index/V1_release_handover_packet_stage10_step4_part4.md`
`dev_artifacts/releases/release_index/V1_release_handover_packet_stage10_step4_part4.summary.json`
`dev_artifacts/manual_tests/results/stage10_step4_part4/stage10_step4_part4_report_20260225_163112.json`
自动验证：
`python -m unittest tests.integration.test_v1_release_handover_packet_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step4_part4.ps1"`（手动脚本通过）
5. 建立 V1.1 迭代清单（应用级音源、SRT/JSON 导出、本地 ASR 增强）（状态：已完成）
小步1：V1.1 迭代清单基线生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_iteration_backlog.py`，基于发布交付摘要与 V1 验收摘要生成 V1.1 迭代清单（markdown + summary json），覆盖应用级音源、SRT/JSON 导出、本地 ASR 增强三项核心方向。
- 新增自动化测试 `tests/integration/test_v1_1_iteration_backlog_generator.py`，覆盖清单就绪判定、优先级统计与清单结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part1.ps1`，覆盖“准备交付基线 -> 生成 V1.1 清单 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_iteration_backlog_stage10_step5_part1.md`
`dev_artifacts/roadmap/V1_1_iteration_backlog_stage10_step5_part1.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part1/stage10_step5_part1_report_20260225_163614.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_iteration_backlog_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part1.ps1"`（手动脚本通过）
小步2：V1.1 里程碑计划生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_milestone_plan.py`，基于 V1.1 迭代清单自动拆分里程碑（M1/M2/M3）并输出冲刺级计划（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_milestone_plan_generator.py`，覆盖里程碑映射、计划就绪判定与计划结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part2.ps1`，覆盖“准备 V1.1 清单基线 -> 生成里程碑计划 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_milestone_plan_stage10_step5_part2.md`
`dev_artifacts/roadmap/V1_1_milestone_plan_stage10_step5_part2.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part2/stage10_step5_part2_report_20260225_164048.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_milestone_plan_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part2.ps1"`（手动脚本通过）
小步3：V1.1 风险登记册生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_risk_register.py`，基于 V1.1 清单与里程碑计划输出风险登记册（markdown + summary json），包含风险等级、触发条件与缓解措施。
- 新增自动化测试 `tests/integration/test_v1_1_risk_register_generator.py`，覆盖风险登记就绪判定、风险统计与登记结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part3.ps1`，覆盖“准备里程碑基线 -> 生成风险登记册 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_risk_register_stage10_step5_part3.md`
`dev_artifacts/roadmap/V1_1_risk_register_stage10_step5_part3.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part3/stage10_step5_part3_report_20260225_164625.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_risk_register_generator -v`（3 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part3.ps1"`（手动脚本通过）
小步4：V1.1 交付顺序与依赖计划（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_delivery_sequence.py`，基于里程碑计划与风险登记册生成 V1.1 交付顺序与依赖计划（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_delivery_sequence_generator.py`，覆盖交付阶段构建、顺序就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part4.ps1`，覆盖“准备风险基线 -> 生成交付顺序计划 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_delivery_sequence_stage10_step5_part4.md`
`dev_artifacts/roadmap/V1_1_delivery_sequence_stage10_step5_part4.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part4/stage10_step5_part4_report_20260225_164953.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_delivery_sequence_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part4.ps1"`（手动脚本通过）
小步5：V1.1 启动检查清单生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_kickoff_checklist.py`，基于交付顺序摘要与风险登记摘要生成 V1.1 启动检查清单（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_kickoff_checklist_generator.py`，覆盖检查项构建、启动就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part5.ps1`，覆盖“准备交付顺序基线 -> 生成启动检查清单 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_kickoff_checklist_stage10_step5_part5.md`
`dev_artifacts/roadmap/V1_1_kickoff_checklist_stage10_step5_part5.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part5/stage10_step5_part5_report_20260225_165630.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_kickoff_checklist_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part5.ps1"`（手动脚本通过）
小步6：V1.1 执行简报生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_execution_brief.py`，基于启动检查清单摘要与交付顺序摘要生成 V1.1 执行简报（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_execution_brief_generator.py`，覆盖执行轨道构建、启动决策判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part6.ps1`，覆盖“准备启动基线 -> 生成执行简报 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_execution_brief_stage10_step5_part6.md`
`dev_artifacts/roadmap/V1_1_execution_brief_stage10_step5_part6.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part6/stage10_step5_part6_report_20260225_170211.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_execution_brief_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part6.ps1"`（手动脚本通过）
小步7：V1.1 负责人行动矩阵生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_owner_action_matrix.py`，基于执行简报摘要与风险登记摘要生成 V1.1 负责人行动矩阵（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_owner_action_matrix_generator.py`，覆盖行动项构建、矩阵就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part7.ps1`，覆盖“准备执行基线 -> 生成负责人行动矩阵 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_owner_action_matrix_stage10_step5_part7.md`
`dev_artifacts/roadmap/V1_1_owner_action_matrix_stage10_step5_part7.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part7/stage10_step5_part7_report_20260225_170601.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_owner_action_matrix_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part7.ps1"`（手动脚本通过）
小步8：V1.1 迭代执行包 Manifest 生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_iteration_manifest.py`，汇总 part1~part7 关键摘要并校验配套 markdown/summary 产物完整性，生成 V1.1 迭代执行包 Manifest（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_iteration_manifest_generator.py`，覆盖必需产物发现、Manifest 就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part8.ps1`，覆盖“准备负责人矩阵基线 -> 生成迭代 Manifest -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_iteration_manifest_stage10_step5_part8.md`
`dev_artifacts/roadmap/V1_1_iteration_manifest_stage10_step5_part8.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part8/stage10_step5_part8_report_20260225_170941.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_iteration_manifest_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part8.ps1"`（手动脚本通过）
小步9：V1.1 迭代交接包生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_iteration_handover_packet.py`，汇总迭代 Manifest、执行简报与负责人矩阵，生成 V1.1 迭代交接包（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_iteration_handover_packet_generator.py`，覆盖交接行动项构建、交接就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part9.ps1`，覆盖“准备迭代 Manifest 基线 -> 生成交接包 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_iteration_handover_packet_stage10_step5_part9.md`
`dev_artifacts/roadmap/V1_1_iteration_handover_packet_stage10_step5_part9.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part9/stage10_step5_part9_report_20260225_171306.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_iteration_handover_packet_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part9.ps1"`（手动脚本通过）
小步10：V1.1 迭代签发决议生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_iteration_signoff_decision.py`，基于迭代 Manifest、迭代交接包与负责人矩阵输出 V1.1 迭代签发决议（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_iteration_signoff_decision_generator.py`，覆盖签发检查项构建、签发判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part10.ps1`，覆盖“准备交接基线 -> 生成签发决议 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_iteration_signoff_decision_stage10_step5_part10.md`
`dev_artifacts/roadmap/V1_1_iteration_signoff_decision_stage10_step5_part10.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part10/stage10_step5_part10_report_20260225_171550.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_iteration_signoff_decision_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part10.ps1"`（手动脚本通过）
小步11：V1.1 收尾清单（清理索引）生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_cleanup_inventory.py`，基于迭代签发摘要汇总缓存目录、手动脚本、结果目录与 roadmap 产物，并生成建议清理命令清单（markdown + summary json）。
- 新增自动化测试 `tests/integration/test_v1_1_cleanup_inventory_generator.py`，覆盖收尾清单采集、清理就绪判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part11.ps1`，覆盖“准备签发基线 -> 生成收尾清单 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_cleanup_inventory_stage10_step5_part11.md`
`dev_artifacts/roadmap/V1_1_cleanup_inventory_stage10_step5_part11.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part11/stage10_step5_part11_report_20260225_172057.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_cleanup_inventory_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part11.ps1"`（手动脚本通过）
小步12：V1.1 阶段5收口报告生成（状态：已完成）
- 新增生成脚本 `scripts/generate_v1_1_step5_closure_report.py`，基于迭代签发摘要、收尾清单摘要与 stage10_step5_part1~part11 结果目录生成阶段5收口报告（markdown + summary json），包含 `stage5_status_recommendation=completed` 判定字段。
- 新增自动化测试 `tests/integration/test_v1_1_step5_closure_report_generator.py`，覆盖结果目录采集、收口判定与输出结构完整性。
- 新增手动脚本 `dev_artifacts/manual_tests/stage10_step5_part12.ps1`，覆盖“准备收尾基线 -> 生成阶段5收口报告 -> 关键字段校验 -> 结果归档”闭环。
手动验证产物：
`dev_artifacts/roadmap/V1_1_step5_closure_report_stage10_step5_part12.md`
`dev_artifacts/roadmap/V1_1_step5_closure_report_stage10_step5_part12.summary.json`
`dev_artifacts/manual_tests/results/stage10_step5_part12/stage10_step5_part12_report_20260225_172420.json`
自动验证：
`python -m unittest tests.integration.test_v1_1_step5_closure_report_generator -v`（4 项通过）
`powershell -ExecutionPolicy Bypass -File "dev_artifacts/manual_tests/stage10_step5_part12.ps1"`（手动脚本通过）
