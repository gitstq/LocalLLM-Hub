"""
模型注册表 - 管理所有已注册的LLM模型
Model Registry - Manages all registered LLM models
"""

import time
import threading
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from ..core.config import ModelConfig


class ModelStatus(Enum):
    """模型状态枚举"""
    REGISTERED = "registered"
    LOADING = "loading"
    READY = "ready"
    BUSY = "busy"
    UNLOADING = "unloading"
    ERROR = "error"
    DISABLED = "disabled"


@dataclass
class ModelInfo:
    """模型运行时信息"""
    name: str
    backend: str
    status: ModelStatus = ModelStatus.REGISTERED
    capabilities: List[str] = field(default_factory=list)
    context_length: int = 4096
    priority: int = 5
    max_tokens: int = 2048
    temperature: float = 0.7
    tags: List[str] = field(default_factory=list)
    description: str = ""
    # 运行时统计
    total_requests: int = 0
    total_tokens: int = 0
    total_errors: int = 0
    avg_latency_ms: float = 0.0
    last_used: float = 0.0
    loaded_at: float = 0.0
    memory_usage_mb: float = 0.0
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "backend": self.backend,
            "status": self.status.value,
            "capabilities": self.capabilities,
            "context_length": self.context_length,
            "priority": self.priority,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "tags": self.tags,
            "description": self.description,
            "total_requests": self.total_requests,
            "total_tokens": self.total_tokens,
            "total_errors": self.total_errors,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
            "last_used": self.last_used,
            "loaded_at": self.loaded_at,
            "memory_usage_mb": round(self.memory_usage_mb, 2),
            "error_message": self.error_message,
        }


class ModelRegistry:
    """模型注册表 - 管理所有模型的注册、加载、卸载和状态"""

    def __init__(self):
        self._models: Dict[str, ModelInfo] = {}
        self._lock = threading.RLock()

    def register(self, config: ModelConfig) -> ModelInfo:
        """注册一个新模型"""
        with self._lock:
            info = ModelInfo(
                name=config.name,
                backend=config.backend,
                capabilities=config.capabilities,
                context_length=config.context_length,
                priority=config.priority,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                tags=config.tags,
                description=config.description,
                status=ModelStatus.REGISTERED if config.enabled else ModelStatus.DISABLED,
            )
            self._models[config.name] = info
            return info

    def unregister(self, name: str) -> bool:
        """注销模型"""
        with self._lock:
            if name in self._models:
                del self._models[name]
                return True
            return False

    def get(self, name: str) -> Optional[ModelInfo]:
        """获取模型信息"""
        return self._models.get(name)

    def get_all(self) -> List[ModelInfo]:
        """获取所有模型信息"""
        return list(self._models.values())

    def get_ready_models(self) -> List[ModelInfo]:
        """获取所有就绪状态的模型"""
        return [m for m in self._models.values() if m.status == ModelStatus.READY]

    def get_by_capability(self, capability: str) -> List[ModelInfo]:
        """根据能力获取模型"""
        return [
            m for m in self._models.values()
            if capability in m.capabilities and m.status == ModelStatus.READY
        ]

    def update_status(self, name: str, status: ModelStatus, error_message: str = "") -> bool:
        """更新模型状态"""
        with self._lock:
            info = self._models.get(name)
            if info:
                info.status = status
                info.error_message = error_message
                if status == ModelStatus.READY:
                    info.loaded_at = time.time()
                return True
            return False

    def record_request(self, name: str, tokens: int, latency_ms: float, is_error: bool = False):
        """记录一次请求"""
        with self._lock:
            info = self._models.get(name)
            if info:
                info.total_requests += 1
                info.total_tokens += tokens
                info.last_used = time.time()
                if is_error:
                    info.total_errors += 1
                else:
                    # 滑动平均延迟
                    alpha = 0.1
                    info.avg_latency_ms = (
                        alpha * latency_ms + (1 - alpha) * info.avg_latency_ms
                    )

    def update_memory_usage(self, name: str, memory_mb: float) -> bool:
        """更新模型内存使用"""
        with self._lock:
            info = self._models.get(name)
            if info:
                info.memory_usage_mb = memory_mb
                return True
            return False

    def get_total_memory_usage(self) -> float:
        """获取所有模型的总内存使用"""
        return sum(m.memory_usage_mb for m in self._models.values())

    def get_summary(self) -> Dict[str, Any]:
        """获取注册表摘要"""
        models = self.get_all()
        return {
            "total_models": len(models),
            "ready_models": len(self.get_ready_models()),
            "total_requests": sum(m.total_requests for m in models),
            "total_tokens": sum(m.total_tokens for m in models),
            "total_errors": sum(m.total_errors for m in models),
            "total_memory_mb": round(self.get_total_memory_usage(), 2),
            "models": [m.to_dict() for m in models],
        }
