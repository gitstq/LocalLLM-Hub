"""
路由策略模块 - 实现多种模型路由策略
Routing Strategies Module - Implements multiple model routing strategies
"""

import re
import time
import random
import threading
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from ..core.registry import ModelInfo, ModelStatus


# 代码相关关键词
CODE_KEYWORDS = [
    "code", "function", "class", "debug", "error", "bug", "fix",
    "implement", "programming", "algorithm", "api", "database",
    "sql", "html", "css", "javascript", "python", "java", "rust",
    "代码", "函数", "类", "调试", "错误", "修复", "实现", "编程",
    "算法", "接口", "数据库", "脚本", "程序", "开发",
]

# 长文本相关关键词
LONG_TEXT_KEYWORDS = [
    "summarize", "summary", "analyze", "document", "article",
    "translate", "long", "detailed", "comprehensive",
    "总结", "摘要", "分析", "文档", "文章", "翻译", "详细",
]

# 推理相关关键词
REASONING_KEYWORDS = [
    "reason", "think", "logic", "math", "calculate", "prove",
    "explain why", "step by step", "derive", "infer",
    "推理", "思考", "逻辑", "数学", "计算", "证明", "解释为什么",
    "逐步", "推导", "判断",
]


@dataclass
class RouteRequest:
    """路由请求"""
    messages: List[Dict[str, str]]
    requested_model: str = "auto"
    stream: bool = False
    max_tokens: int = 2048
    temperature: float = 0.7

    def get_last_user_message(self) -> str:
        """获取最后一条用户消息"""
        for msg in reversed(self.messages):
            if msg.get("role") == "user":
                return msg.get("content", "")
        return ""

    def estimate_input_tokens(self) -> int:
        """估算输入token数"""
        total_chars = sum(len(m.get("content", "")) for m in self.messages)
        return max(1, total_chars // 4)


class BaseRouter(ABC):
    """路由策略基类"""

    @abstractmethod
    def select_model(self, request: RouteRequest, models: List[ModelInfo]) -> Optional[ModelInfo]:
        """根据请求选择最优模型"""
        pass

    @abstractmethod
    def name(self) -> str:
        """策略名称"""
        pass


class SmartRouter(BaseRouter):
    """智能路由 - 根据请求内容自动匹配最合适的模型"""

    def name(self) -> str:
        return "smart"

    def select_model(self, request: RouteRequest, models: List[ModelInfo]) -> Optional[ModelInfo]:
        """智能选择模型"""
        if not models:
            return None

        # 如果指定了具体模型
        if request.requested_model != "auto":
            for m in models:
                if m.name == request.requested_model:
                    return m
            # 指定模型不可用，尝试降级
            return self._select_by_capability(request, models)

        return self._select_by_capability(request, models)

    def _select_by_capability(self, request: RouteRequest, models: List[ModelInfo]) -> Optional[ModelInfo]:
        """根据请求内容的能力需求选择模型"""
        user_msg = request.get_last_user_message().lower()
        estimated_tokens = request.estimate_input_tokens()

        # 分析请求类型
        is_code_request = any(kw in user_msg for kw in CODE_KEYWORDS)
        is_long_text = any(kw in user_msg for kw in LONG_TEXT_KEYWORDS) or estimated_tokens > 2000
        is_reasoning = any(kw in user_msg for kw in REASONING_KEYWORDS)

        # 按优先级排序候选模型
        candidates = sorted(models, key=lambda m: m.priority, reverse=True)

        # 根据请求类型筛选
        if is_code_request:
            code_models = [m for m in candidates if "code" in m.capabilities]
            if code_models:
                return self._pick_best(code_models, request)

        if is_reasoning:
            reasoning_models = [m for m in candidates if "reasoning" in m.capabilities]
            if reasoning_models:
                return self._pick_best(reasoning_models, request)

        if is_long_text:
            # 选择上下文窗口最大的模型
            long_ctx_models = sorted(
                candidates,
                key=lambda m: m.context_length,
                reverse=True,
            )
            if long_ctx_models:
                return long_ctx_models[0]

        # 默认选择优先级最高的就绪模型
        return self._pick_best(candidates, request)

    def _pick_best(self, candidates: List[ModelInfo], request: RouteRequest) -> Optional[ModelInfo]:
        """从候选模型中选择最佳"""
        if not candidates:
            return None

        # 优先选择延迟低、最近使用过的模型
        scored = []
        for m in candidates:
            score = m.priority * 10
            # 延迟越低越好
            if m.avg_latency_ms > 0:
                score -= m.avg_latency_ms * 0.01
            # 最近使用过的模型有轻微加分（缓存热度）
            if m.last_used > 0:
                time_since_use = time.time() - m.last_used
                if time_since_use < 300:  # 5分钟内使用过
                    score += 2
            # 错误率惩罚
            if m.total_requests > 0:
                error_rate = m.total_errors / m.total_requests
                score -= error_rate * 20
            scored.append((score, m))

        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[0][1]


class RoundRobinRouter(BaseRouter):
    """轮询路由 - 在可用模型间均匀分配请求"""

    def __init__(self):
        self._index = 0
        self._lock = threading.Lock()

    def name(self) -> str:
        return "round-robin"

    def select_model(self, request: RouteRequest, models: List[ModelInfo]) -> Optional[ModelInfo]:
        """轮询选择模型"""
        if not models:
            return None

        # 如果指定了具体模型
        if request.requested_model != "auto":
            for m in models:
                if m.name == request.requested_model:
                    return m

        with self._lock:
            model = models[self._index % len(models)]
            self._index += 1
            return model


class PriorityRouter(BaseRouter):
    """优先级路由 - 按配置优先级选择模型"""

    def name(self) -> str:
        return "priority"

    def select_model(self, request: RouteRequest, models: List[ModelInfo]) -> Optional[ModelInfo]:
        """按优先级选择模型"""
        if not models:
            return None

        # 如果指定了具体模型
        if request.requested_model != "auto":
            for m in models:
                if m.name == request.requested_model:
                    return m

        # 按优先级排序
        sorted_models = sorted(models, key=lambda m: m.priority, reverse=True)
        return sorted_models[0]


def get_router(strategy: str) -> BaseRouter:
    """根据策略名称获取路由器实例"""
    routers = {
        "smart": SmartRouter,
        "round-robin": RoundRobinRouter,
        "priority": PriorityRouter,
    }
    router_cls = routers.get(strategy, SmartRouter)
    return router_cls()
