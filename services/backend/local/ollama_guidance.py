from __future__ import annotations

from dataclasses import dataclass

from .ollama_detection import OllamaInstallStatus
from .ollama_models import OllamaModelAvailability


@dataclass(frozen=True, slots=True)
class GuidanceStep:
    title: str
    detail: str
    command: str | None = None
    url: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "title": self.title,
            "detail": self.detail,
            "command": self.command,
            "url": self.url,
        }


@dataclass(frozen=True, slots=True)
class OllamaDependencyGuidance:
    ready: bool
    stage: str
    message: str
    steps: list[GuidanceStep]
    install_status: OllamaInstallStatus
    model_status: OllamaModelAvailability | None

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "ready": self.ready,
            "stage": self.stage,
            "message": self.message,
            "steps": [step.to_dict() for step in self.steps],
            "install_status": self.install_status.to_dict(),
            "model_status": self.model_status.to_dict() if self.model_status is not None else None,
        }
        return payload


def build_ollama_dependency_guidance(
    *,
    install_status: OllamaInstallStatus,
    model_status: OllamaModelAvailability | None,
) -> OllamaDependencyGuidance:
    if not install_status.installed:
        steps = [
            GuidanceStep(
                title="安装 Ollama",
                detail="请先安装 Ollama 客户端。",
                url="https://ollama.com/download",
            ),
            GuidanceStep(
                title="验证安装",
                detail="安装完成后执行版本命令确认可用。",
                command="ollama --version",
            ),
        ]
        return OllamaDependencyGuidance(
            ready=False,
            stage="install_missing",
            message="未检测到 Ollama，请先安装。",
            steps=steps,
            install_status=install_status,
            model_status=model_status,
        )

    if model_status is None:
        return OllamaDependencyGuidance(
            ready=False,
            stage="model_check_unavailable",
            message="无法完成模型检查，请稍后重试。",
            steps=[
                GuidanceStep(
                    title="检查 Ollama 服务",
                    detail="确认 Ollama 可执行并可返回模型列表。",
                    command="ollama list",
                )
            ],
            install_status=install_status,
            model_status=model_status,
        )

    if not model_status.installed:
        return OllamaDependencyGuidance(
            ready=False,
            stage="runtime_unavailable",
            message="Ollama 当前不可用，请检查安装或运行状态。",
            steps=[
                GuidanceStep(
                    title="检查 Ollama 状态",
                    detail=model_status.detail or "确认 Ollama 可用后重试。",
                    command="ollama list",
                )
            ],
            install_status=install_status,
            model_status=model_status,
        )

    if model_status.missing_models:
        steps = [
            GuidanceStep(
                title=f"下载模型 {name}",
                detail="执行拉取命令下载缺失模型。",
                command=f"ollama pull {name}",
            )
            for name in model_status.missing_models
        ]
        steps.append(
            GuidanceStep(
                title="验证模型可用性",
                detail="下载后再次执行模型检查。",
                command="ollama list",
            )
        )
        return OllamaDependencyGuidance(
            ready=False,
            stage="model_missing",
            message="检测到缺失模型，请先下载后再切换本地模式。",
            steps=steps,
            install_status=install_status,
            model_status=model_status,
        )

    return OllamaDependencyGuidance(
        ready=True,
        stage="ready",
        message="Ollama 与目标模型均可用。",
        steps=[
            GuidanceStep(
                title="本地模式可用",
                detail="已满足本地模式运行条件，可继续启动本地推理链路。",
            )
        ],
        install_status=install_status,
        model_status=model_status,
    )
