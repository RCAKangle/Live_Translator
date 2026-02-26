# UI 重构执行计划 (UI Optimization Execution Plan)

> 本文档遵循 `LLM_codeing_rule.md` 的增量交付与状态追踪原则。
> 每个 Stage 必须具有明确的验收标准和验证用例。必须在当前 Stage 被标记为“已完成 (Complete)”并输出手工验证脚本后，才能进入下一 Stage。

## Stage 1: 前端基础设施与设计系统搭建 (Foundation)
**Goal**: 在 `apps/desktop` 或其子目录中初始化现代化的前端技术栈（React + TypeScript + Vite + TailwindCSS + Framer Motion），并准备好基础的基础设施。
**Success Criteria**: 
- 成功初始化项目结构。
- TailwindCSS 成功应用（能渲染带样式的初始页面）。
- 确认可正常调用构建和开发服务器 (`npm run dev`)。
**Tests**: `dev_artifacts/manual_tests/stage1_ui_foundation.ps1`
**Status**: Complete

## Stage 2: 核心状态管理与后端通信层封装 (API & Hooks)
**Goal**: 建立前端与后端 API 的通信层，利用 custom hooks（如 `useAudioStatus`, `useSubtitles`）替代单纯的 fetch 轮询，保持组件代码的清晰。
**Success Criteria**: 
- 能够向后端 `/api/health` 或 `/api/audio/status` 正常发请求。
- 状态可正确绑定到 React 组件。
**Tests**: `dev_artifacts/manual_tests/stage2_api_hooks.ps1`
**Status**: Complete

## Stage 3: 主控台与全局状态组件开发 (Control Center)
**Goal**: 开发基于 Glassmorphism 的主控面板，包含音频波形可视化占位、极简的控制按钮（开始/暂停）、以及语种切换选择器。
**Success Criteria**: 
- UI 完全匹配“高级感”与“动态设计”的要求。
- 按钮按下具备真实的物理阻尼反馈 (Framer Motion)。
- 界面能够透明悬浮于桌面之上（需要配置 Tauri 样式）。
**Tests**: `dev_artifacts/manual_tests/stage3_control_center.ps1`
**Status**: Complete

## Stage 4: 实时字幕悬浮舱开发 (Subtitle Overlay)
**Goal**: 实现带有平滑滚动与流光动效的实时字幕列表视图。
**Success Criteria**: 
- 原文与译文采用深色高级排版。
- 加入新字幕时具备平滑推挤动效 (Spring Layout)。
- 当字幕状态为 `translating` 时，显示优雅的呼吸灯或骨架屏动画。
**Tests**: `dev_artifacts/manual_tests/stage4_subtitle_overlay.ps1`
**Status**: Complete

## Stage 5: 首次引导向导与细节打磨 (Onboarding & Polish)
**Goal**: 将 API Key 填写与 Ollama 本地模型检测流接入具有动画翻页效果的 Onboarding 页面，替换掉原有粗糙的设置面板。
**Success Criteria**: 
- 新用户首次打开应用能看到丝滑的二选一卡片（API vs Local）。
- 错误提示或输入框聚焦时具备发光动画。
**Tests**: `dev_artifacts/manual_tests/stage5_onboarding.ps1`
**Status**: Complete

## Stage 6: Tauri 桌面端集成与原生产物构建 (Desktop Integration)
**Goal**: 将 React UI 打包并集成到 Tauri 中，实现本地化应用并替换当前的纯浏览器访问形态。
**Success Criteria**: 
- 配置 `tauri.conf.json`，启用无边框透明窗口 (`transparent: true, decorations: false`)。
- 启动 Tauri 时能自动运行编译好的前端页面。
- 提供将应用打包成单独可执行文件 (.exe) 的构建验证路径。
**Tests**: 
- 运行 `npm run tauri build` 验证 Tauri 原生应用能否成功编译并运行出无边框的界面。
**Status**: Complete
