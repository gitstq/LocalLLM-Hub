"""
配置管理模块 - 负责加载和管理YAML配置文件
Configuration Management Module - Handles YAML config file loading and management
"""

import os
import yaml
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path


@dataclass
class ServerConfig:
    """服务器配置"""
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4
    log_level: str = "INFO"
    cors_enabled: bool = True
    dashboard_enabled: bool = False


@dataclass
class ResourceConfig:
    """资源配置"""
    max_gpu_memory_mb: int = 8192
    max_cpu_memory_mb: int = 16384
    auto_unload_minutes: int = 30
    max_concurrent_requests: int = 10


@dataclass
class RouterConfig:
    """路由配置"""
    strategy: str = "smart"  # smart | round-robin | priority
    default_model: str = "auto"
    fallback_enabled: bool = True
    request_timeout: int = 120


@dataclass
class ModelConfig:
    """单个模型配置"""
    name: str = ""
    backend: str = "ollama"  # ollama | llama-cpp | vllm
    model_id: Optional[str] = None
    model_path: Optional[str] = None
    capabilities: List[str] = field(default_factory=lambda: ["chat"])
    context_length: int = 4096
    priority: int = 5
    max_tokens: int = 2048
    temperature: float = 0.7
    enabled: bool = True
    tags: List[str] = field(default_factory=list)
    description: str = ""


@dataclass
class HubConfig:
    """Hub主配置"""
    server: ServerConfig = field(default_factory=ServerConfig)
    resource: ResourceConfig = field(default_factory=ResourceConfig)
    router: RouterConfig = field(default_factory=RouterConfig)
    models: List[ModelConfig] = field(default_factory=list)
    config_path: str = ""

    @classmethod
    def from_yaml(cls, config_path: str) -> "HubConfig":
        """从YAML文件加载配置"""
        path = Path(config_path)
        if not path.exists():
            return cls(config_path=config_path)

        with open(path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

        server_raw = raw.get("server", {})
        resource_raw = raw.get("resource", {})
        router_raw = raw.get("router", {})
        models_raw = raw.get("models", [])

        server = ServerConfig(
            host=server_raw.get("host", "0.0.0.0"),
            port=server_raw.get("port", 8000),
            workers=server_raw.get("workers", 4),
            log_level=server_raw.get("log_level", "INFO"),
            cors_enabled=server_raw.get("cors_enabled", True),
            dashboard_enabled=server_raw.get("dashboard_enabled", False),
        )

        resource = ResourceConfig(
            max_gpu_memory_mb=resource_raw.get("max_gpu_memory_mb", 8192),
            max_cpu_memory_mb=resource_raw.get("max_cpu_memory_mb", 16384),
            auto_unload_minutes=resource_raw.get("auto_unload_minutes", 30),
            max_concurrent_requests=resource_raw.get("max_concurrent_requests", 10),
        )

        router = RouterConfig(
            strategy=router_raw.get("strategy", "smart"),
            default_model=router_raw.get("default_model", "auto"),
            fallback_enabled=router_raw.get("fallback_enabled", True),
            request_timeout=router_raw.get("request_timeout", 120),
        )

        models = []
        for m in models_raw:
            models.append(ModelConfig(
                name=m.get("name", ""),
                backend=m.get("backend", "ollama"),
                model_id=m.get("model_id"),
                model_path=m.get("model_path"),
                capabilities=m.get("capabilities", ["chat"]),
                context_length=m.get("context_length", 4096),
                priority=m.get("priority", 5),
                max_tokens=m.get("max_tokens", 2048),
                temperature=m.get("temperature", 0.7),
                enabled=m.get("enabled", True),
                tags=m.get("tags", []),
                description=m.get("description", ""),
            ))

        return cls(
            server=server,
            resource=resource,
            router=router,
            models=models,
            config_path=str(path),
        )

    def to_yaml(self, output_path: str) -> None:
        """将配置导出为YAML文件"""
        data = {
            "server": {
                "host": self.server.host,
                "port": self.server.port,
                "workers": self.server.workers,
                "log_level": self.server.log_level,
                "cors_enabled": self.server.cors_enabled,
                "dashboard_enabled": self.server.dashboard_enabled,
            },
            "resource": {
                "max_gpu_memory_mb": self.resource.max_gpu_memory_mb,
                "max_cpu_memory_mb": self.resource.max_cpu_memory_mb,
                "auto_unload_minutes": self.resource.auto_unload_minutes,
                "max_concurrent_requests": self.resource.max_concurrent_requests,
            },
            "router": {
                "strategy": self.router.strategy,
                "default_model": self.router.default_model,
                "fallback_enabled": self.router.fallback_enabled,
                "request_timeout": self.router.request_timeout,
            },
            "models": [
                {
                    "name": m.name,
                    "backend": m.backend,
                    "model_id": m.model_id,
                    "model_path": m.model_path,
                    "capabilities": m.capabilities,
                    "context_length": m.context_length,
                    "priority": m.priority,
                    "max_tokens": m.max_tokens,
                    "temperature": m.temperature,
                    "enabled": m.enabled,
                    "tags": m.tags,
                    "description": m.description,
                }
                for m in self.models
            ],
        }
        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)

    def get_model_config(self, name: str) -> Optional[ModelConfig]:
        """根据名称获取模型配置"""
        for m in self.models:
            if m.name == name:
                return m
        return None

    def add_model_config(self, model_config: ModelConfig) -> None:
        """添加模型配置"""
        # 如果同名模型已存在，先移除
        self.models = [m for m in self.models if m.name != model_config.name]
        self.models.append(model_config)

    def remove_model_config(self, name: str) -> bool:
        """移除模型配置"""
        original_len = len(self.models)
        self.models = [m for m in self.models if m.name != name]
        return len(self.models) < original_len
