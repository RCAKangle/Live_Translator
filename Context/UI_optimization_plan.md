# Live Translator V1.1 - 桌面端 UI 顶级重构计划

## 1. 核心设计理念 (Design Philosophy)
基于 V1 阶段已经极其稳定、强健的后端音频与翻译链路，本次前端重构将彻底摒弃原本的粗糙原型，目标是打造一款**“现代化设计、极具动态美感的高规格”**桌面应用应用。

**三大核心视觉原则：**
- **Glassmorphism (毛玻璃拟物化)**: 抛弃死板的纯色实心背景，采用大面积的磨砂层（Backdrop Blur）、通透色板，使其能优雅地悬浮于用户的桌面、视频、会议窗口之上。
- **Dynamic & Reactive (动态感与响应式反馈)**: 核心是“微动画”。所有的交互（悬浮、点击、开启会话、状态转换）都应具备极其丝滑的 60fps / 120fps 过渡效果。音频输入强度的变化将会被映射到 UI 的视觉反馈上。
- **Premium Dark Mode (极致深色模式)**: 以极致纯净的深色系为主导，辅以高对比度的点缀色（如荧光蓝、紫红渐变），提供黑客 / 极客级别的的高级质感。同时支持同等精细的浅色模式 (Light Mode)。

## 2. 技术栈选型 (Tech Stack)
结合已定义的 Tauri 2 架构，前端采用现代化的主流 Web 栈：
- **框架**: `React 18` + `TypeScript` + `Vite`
- **样式**: `TailwindCSS v3/v4` (用于极速原子化响应式布局) + `Vanilla CSS variables`
- **动画引擎**: `Framer Motion` (处理弹簧物理动画 (Spring Physics)、布局切换动画、打字机出场动画等)
- **组件原语**: `Radix UI` 或 `Shadcn UI` (无样式、高可访问性底层) + 自定义美化
- **字体库**: `Inter` 或 `Outfit` (替代传统的微软雅黑/Segoe UI)，使用无衬线几何字体提升科技感。

## 3. 核心界面模块设计 (UI Architecture)

### 3.1 主控台 (Control Center - 沉浸式极简面板)
不再像旧版那样把所有元素平铺直叙，主控台应紧凑且精致。
- **主状态环 / 音频可视化器 (Audio Visualizer)**:
  - 界面中央或顶部具有一个动态的圆环或声波条。
  - 直接对接后端的 `/api/audio/status` 的 `activity_level` 与 `peak_level`，当有声音输入时，声波会平滑起伏并散发光晕。
- **极简控制岛 (Dynamic Island Style Controls)**:
  - 设计成类似 macOS 动态岛或悬浮工具栏 (Floating Action Bar) 的风格。
  - 左侧: 音源选择 (下拉菜单采用毛玻璃菜单)。
  - 中间: 巨大的、带液态渐变色的 **Start/Stop** 按钮，点击时有真实的物理按压反馈。
  - 右侧: 紧凑的源语言与目标语言切换器。

### 3.2 引导向导 (Onboarding & Quick Setup)
针对“解压即用”和模型下载配置：
- **卡片式翻页设计**: 首次启动不展示复杂设置，而是以全屏或者居中弹窗卡片呈现。
- 第一步: 极致欢迎语与应用定位。
- 第二步: 提供优雅的两组发光卡片二选一：【⚡️ 极速 API 模式】 vs 【🔒 本地严密防泄漏模式 (Ollama)】。
- 引导填写 API Key 的输入框具备光标霓虹动画；本地检测 Ollama 缺失时给出友好的动画指南。

### 3.3 实时字幕全屏/悬浮舱 (Live Subtitle Overlay)
这是应用最核心的视图层，必须呈现高级感：
- **无边框透明窗口层 (Tauri Transparent Window)**: 允许用户将其作为遮罩盖在任何其他软件上方。
- **双语流排版**:
  - 原文采用较小、偏灰度 (`text-gray-400`) 的字号。
  - 译文采用重点高亮字体 (`text-white`、稍大的字重)。
- **文本生成状态律动 (Text Status Animations)**:
  - `Recognizing...` (识别中): 文本呈现呼吸灯效果闪烁，或是波浪出字。
  - `Translating...` (翻译中): 译文区域出现优雅的骨架屏（Skeleton Loader）或微弱的流光刷过。
  - `Translated` (翻译完成): 文本锁定，流光瞬间收敛，颜色高亮展示。
- **自动锚定滚动 (Smooth Auto-scroll)**: 当新翻译到达时，列表并非生硬地跳跃，而是使用 Framer Motion 实现带有弹簧参数的丝滑推挤动画 (Spring layout animations)。

### 3.4 “设置”呼出侧边栏 (Settings Drawer)
将低频操作（日志、导出、详细配置）隐藏。
- 点击设置齿轮时，从屏幕右侧或下方以毛玻璃效果滑出 Drawer 控制面板。
- 支持开启关闭时间戳、自动保存、更改快捷键控制等。

## 4. 优化实施路线图 (Implementation Roadmap)

1. **Phase 1: 基础设施搭建 (Foundation)**
   - 使用 `create-vite` 在 `apps/desktop` 构建全新的 React + TS 模板。
   - 引入 TailwindCSS 并配置全局深色系设计令牌 (Design Tokens, 包含专属调色板与玻璃拟物化阴影)。
   - 引入 `lucide-react` 作为图标库。
2. **Phase 2: 后端集成抽象 (API Layer)**
   - 编写优雅的异步 React Hooks (`useSession`, `useAudioStatus`, `useSubtitles`) 以替换纯 JS `fetch` 轮询方案。
   - 解决 Tauri 无边框窗口控制 API (`@tauri-apps/api/window`) 集成配置。
3. **Phase 3: 组件库与主控实现 (Components)**
   - 开发基础组件: 渐变光晕按钮、流光输入框、极致下拉菜单。
   - 实现**控制台面板**与动态呼吸灯可视化。
4. **Phase 4: 字幕悬浮舱实现 (The Subtitle Live Feed)**
   - 开发基于 Framer Motion 的实时滚动消息列表。
   - 实现原/译文组合卡片以及状态指示符 (Status LED)。
5. **Phase 5: 交付与润色 (Polish)**
   - 接入 Onboarding 向导流。
   - 调优最终界面的动画延迟、物理弹簧阻尼比，确保全称流畅使用。

> 总结：接下来的 UI 改造将把该项目从“实验室极客原型”直接跃升至“商业级 Premium 桌面软件”。
