"""
推理路由器 - 统一的推理请求入口
Inference Router - Unified inference request entry point
"""

import time
import asyncio
import logging
from typing import List, Optional, Dict, Any, AsyncIterator
from dataclasses import dataclass

from ..core.config import HubConfig
from ..core.registry import ModelRegistry, ModelInfo, ModelStatus
from ..models.base import BaseModel, ChatMessage, CompletionResult
from .strategies import BaseRouter, get_router, RouteRequest

logger = logging.getLogger(__name__)


@dataclass
class InferenceStats:
    """推理统计"""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_tokens: int = 0
    total_latency_ms: float = 0.0
    avg_latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "total_tokens": self.total_tokens,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
        }


class InferenceRouter:
    """推理路由器 - 管理模型实例并路由推理请求"""

    def __init__(self, config: HubConfig, registry: ModelRegistry):
        self._config = config
        self._registry = registry
        self._model_instances: Dict[str, BaseModel] = {}
        self._router: BaseRouter = get_router(config.router.strategy)
        self._stats = InferenceStats()
        self._lock = asyncio.Lock()
        self._request_semaphore: Optional[asyncio.Semaphore] = None

    async def initialize(self):
        """初始化路由器"""
        max_concurrent = self._config.resource.max_concurrent_requests
        self._request_semaphore = asyncio.Semaphore(max_concurrent)

        # 注册所有配置中的模型
        for model_config in self._config.models:
            self._registry.register(model_config)

        logger.info(f"Router initialized with strategy: {self._router.name()}")
        logger.info(f"Registered {len(self._config.models)} models")

    async def chat(
        self,
        messages: List[Dict[str, str]],
        model: str = "auto",
        max_tokens: int = 2048,
        temperature: float = 0.7,
        stream: bool = False,
        tools: Optional[List[Dict]] = None,
    ) -> CompletionResult:
        """发送聊天请求"""
        async with self._request_semaphore:
            route_request = RouteRequest(
                messages=messages,
                requested_model=model,
                stream=stream,
                max_tokens=max_tokens,
                temperature=temperature,
            )

            # 选择模型
            model_info = self._select_model(route_request)
            if not model_info:
                return CompletionResult(
                    content="[Error] No available model found for this request",
                    model="none",
                    finish_reason="error",
                )

            # 确保模型已加载
            model_instance = await self._ensure_loaded(model_info)
            if not model_instance:
                return CompletionResult(
                    content=f"[Error] Failed to load model '{model_info.name}'",
                    model=model_info.name,
                    finish_reason="error",
                )

            # 转换消息格式
            chat_messages = [
                ChatMessage.from_dict(m) for m in messages
            ]

            # 发送请求
            start_time = time.time()
            try:
                result = await model_instance.chat(
                    messages=chat_messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=False,
                    tools=tools,
                )

                # 更新统计
                self._stats.total_requests += 1
                self._stats.successful_requests += 1
                self._stats.total_tokens += result.usage.get("total_tokens", 0)
                self._stats.total_latency_ms += result.latency_ms
                self._stats.avg_latency_ms = (
                    self._stats.total_latency_ms / self._stats.successful_requests
                )

                # 更新模型统计
                self._registry.record_request(
                    model_info.name,
                    result.usage.get("total_tokens", 0),
                    result.latency_ms,
                )

                return result

            except Exception as e:
                logger.error(f"Inference error for model '{model_info.name}': {e}")
                self._stats.total_requests += 1
                self._stats.failed_requests += 1
                self._registry.record_request(
                    model_info.name, 0, 0, is_error=True
                )
                return CompletionResult(
                    content=f"[Error] Inference failed: {e}",
                    model=model_info.name,
                    finish_reason="error",
                    latency_ms=(time.time() - start_time) * 1000,
                )

    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        model: str = "auto",
        max_tokens: int = 2048,
        temperature: float = 0.7,
        tools: Optional[List[Dict]] = None,
    ) -> AsyncIterator[str]:
        """流式聊天请求"""
        async with self._request_semaphore:
            route_request = RouteRequest(
                messages=messages,
                requested_model=model,
                stream=True,
                max_tokens=max_tokens,
                temperature=temperature,
            )

            model_info = self._select_model(route_request)
            if not model_info:
                yield "[Error] No available model found"
                return

            model_instance = await self._ensure_loaded(model_info)
            if not model_instance:
                yield f"[Error] Failed to load model '{model_info.name}'"
                return

            chat_messages = [ChatMessage.from_dict(m) for m in messages]

            try:
                async for chunk in model_instance.chat_stream(
                    messages=chat_messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    tools=tools,
                ):
                    yield chunk

                self._stats.total_requests += 1
                self._stats.successful_requests += 1
                self._registry.record_request(model_info.name, 0, 0)

            except Exception as e:
                logger.error(f"Stream error for model '{model_info.name}': {e}")
                yield f"[Error] Stream failed: {e}"
                self._stats.total_requests += 1
                self._stats.failed_requests += 1

    def _select_model(self, request: RouteRequest) -> Optional[ModelInfo]:
        """选择模型"""
        ready_models = self._registry.get_ready_models()
        if not ready_models:
            # 尝试加载已注册但未就绪的模型
            all_models = self._registry.get_all()
            if all_models:
                logger.info("No ready models, returning first registered model for loading")
                return all_models[0]
            return None

        return self._router.select_model(request, ready_models)

    async def _ensure_loaded(self, model_info: ModelInfo) -> Optional[BaseModel]:
        """确保模型已加载"""
        # 检查缓存
        if model_info.name in self._model_instances:
            instance = self._model_instances[model_info.name]
            if instance.is_loaded:
                return instance

        # 查找或创建模型实例
        instance = self._create_model_instance(model_info)
        if not instance:
            return None

        # 加载模型
        self._registry.update_status(model_info.name, ModelStatus.LOADING)
        load_result = await instance.load()

        if load_result.success:
            self._model_instances[model_info.name] = instance
            self._registry.update_status(model_info.name, ModelStatus.READY)
            self._registry.update_memory_usage(
                model_info.name, load_result.memory_usage_mb
            )
            logger.info(f"Model '{model_info.name}' loaded successfully")
            return instance
        else:
            self._registry.update_status(
                model_info.name, ModelStatus.ERROR, load_result.error_message
            )
            logger.error(f"Failed to load model '{model_info.name}': {load_result.error_message}")
            return None

    def _create_model_instance(self, model_info: ModelInfo) -> Optional[BaseModel]:
        """根据后端类型创建模型实例"""
        try:
            if model_info.backend == "ollama":
                from ..models.ollama import OllamaModel
                model_config = self._config.get_model_config(model_info.name)
                return OllamaModel(
                    name=model_info.name,
                    model_id=model_config.model_id if model_config else model_info.name,
                )
            elif model_info.backend == "llama-cpp":
                from ..models.llama_cpp import LlamaCppModel
                model_config = self._config.get_model_config(model_info.name)
                return LlamaCppModel(
                    name=model_info.name,
                    model_path=model_config.model_path if model_config else "",
                )
            else:
                logger.error(f"Unsupported backend: {model_info.backend}")
                return None
        except Exception as e:
            logger.error(f"Failed to create model instance: {e}")
            return None

    async def load_model(self, name: str) -> bool:
        """手动加载指定模型"""
        model_info = self._registry.get(name)
        if not model_info:
            logger.error(f"Model '{name}' not found in registry")
            return False

        instance = await self._ensure_loaded(model_info)
        return instance is not None

    async def unload_model(self, name: str) -> bool:
        """手动卸载指定模型"""
        instance = self._model_instances.get(name)
        if instance:
            await instance.unload()
            del self._model_instances[name]
            self._registry.update_status(name, ModelStatus.REGISTERED)
            self._registry.update_memory_usage(name, 0)
            logger.info(f"Model '{name}' unloaded")
            return True
        return False

    def get_stats(self) -> Dict[str, Any]:
        """获取路由统计"""
        return {
            "router_strategy": self._router.name(),
            "loaded_models": list(self._model_instances.keys()),
            "stats": self._stats.to_dict(),
            "registry": self._registry.get_summary(),
        }

    def get_available_models(self) -> List[Dict[str, Any]]:
        """获取可用模型列表"""
        models = self._registry.get_all()
        return [m.to_dict() for m in models]
