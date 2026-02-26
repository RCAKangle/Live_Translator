# Live Translator

实时翻译器（Windows 优先）项目。  
核心目标是捕捉系统播放音频，进行实时转录与翻译，并在本地网页界面展示。

## 主要功能

- Windows WASAPI Loopback 音频捕捉（系统声卡回环）。
- 实时 ASR 转录与翻译（支持 API 模式与本地模式）。
- 内置 Web UI：会话控制、基础设置、快速引导。
- 运行时目录自动管理：`runtime/config`、`runtime/logs`、`runtime/exports`。
- 便携打包发布（`LiveTranslator.exe` + 启动脚本）。

## 运行要求

- 操作系统：Windows 10/11 x64。
- Python：3.11（源码运行时）。
- API 模式：可用的服务 API Key 与网络连接。
- 本地模式：已安装 Ollama，并已拉取目标模型。


## 源码运行（开发/调试）

1. 安装依赖（示例）：
```powershell
python -m pip install fastapi uvicorn pyaudiowpatch pyinstaller
```

2. 启动桌面便携入口（推荐）：
```powershell
python -m apps.desktop.portable_app
```

3. 打开界面：
- `http://127.0.0.1:18080/ui`

也可直接启动后端：
```powershell
python -m services.backend.app.run_backend --host 127.0.0.1 --port 18080 --config runtime/config/app_config.json
```

## 打包发布（Windows）

1. 构建便携包：
```powershell
powershell -ExecutionPolicy Bypass -File "scripts/build_windows_portable_release.ps1" -Version "0.1.0"
```

2. 进入输出目录（示例）：
- `dev_artifacts/releases/LiveTranslator_windows_x64_v0.1.0`

3. 启动：
- `Start-LiveTranslator.ps1`
- 或 `LiveTranslator.exe`

## 首次使用

1. 打开 UI 后进入 `Quick Start Guide`。
2. API 模式：填写 API Key（可用快速配置入口）。
3. 本地模式：检查 Ollama 与模型状态。
4. 开始会话，播放系统音频，观察实时转录/翻译结果。

## 常见排查

- 后端未启动：检查 `runtime/logs/backend.log`。
- 无转录结果：确认音频设备输出正常，且当前模式配置完整（API Key / Ollama 模型）。
- 本地模式不可用：先验证 `ollama --version` 与模型可用性。

