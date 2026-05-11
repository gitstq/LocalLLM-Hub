"""
LocalLLM Hub 单元测试
LocalLLM Hub Unit Tests
"""

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from localllm_hub.core.config import HubConfig, ModelConfig, ServerConfig, RouterConfig
from localllm_hub.core.registry import ModelRegistry, ModelInfo, ModelStatus
from localllm_hub.core.resource import ResourceManager, SystemResources
from localllm_hub.models.base import BaseModel, ChatMessage, CompletionResult, ModelLoadResult
from localllm_hub.routers.strategies import (
    SmartRouter, RoundRobinRouter, PriorityRouter,
    RouteRequest, get_router,
)


class TestHubConfig(unittest.TestCase):
    """配置管理测试"""

    def test_default_config(self):
        """测试默认配置"""
        config = HubConfig()
        self.assertEqual(config.server.host, "0.0.0.0")
        self.assertEqual(config.server.port, 8000)
        self.assertEqual(config.router.strategy, "smart")
        self.assertEqual(len(config.models), 0)

    def test_model_config_operations(self):
        """测试模型配置增删"""
        config = HubConfig()
        mc = ModelConfig(name="test-model", backend="ollama", model_id="llama3")
        config.add_model_config(mc)

        self.assertEqual(len(config.models), 1)
        self.assertIsNotNone(config.get_model_config("test-model"))

        config.remove_model_config("test-model")
        self.assertEqual(len(config.models), 0)
        self.assertIsNone(config.get_model_config("test-model"))

    def test_to_yaml_and_from_yaml(self):
        """测试YAML序列化和反序列化"""
        config = HubConfig()
        config.add_model_config(ModelConfig(
            name="test", backend="ollama", model_id="llama3",
            capabilities=["chat", "code"], context_length=8192, priority=8,
        ))

        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".yaml", delete=False, mode="w") as f:
            config.to_yaml(f.name)
            loaded = HubConfig.from_yaml(f.name)

        self.assertEqual(len(loaded.models), 1)
        self.assertEqual(loaded.models[0].name, "test")
        self.assertEqual(loaded.models[0].backend, "ollama")
        self.assertEqual(loaded.models[0].capabilities, ["chat", "code"])
        self.assertEqual(loaded.models[0].context_length, 8192)
        self.assertEqual(loaded.models[0].priority, 8)

        os.unlink(f.name)


class TestModelRegistry(unittest.TestCase):
    """模型注册表测试"""

    def test_register_and_get(self):
        """测试注册和获取"""
        registry = ModelRegistry()
        config = ModelConfig(name="test", backend="ollama")
        info = registry.register(config)

        self.assertEqual(info.name, "test")
        self.assertEqual(info.backend, "ollama")
        self.assertEqual(info.status, ModelStatus.REGISTERED)

        retrieved = registry.get("test")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.name, "test")

    def test_unregister(self):
        """测试注销"""
        registry = ModelRegistry()
        config = ModelConfig(name="test", backend="ollama")
        registry.register(config)

        self.assertTrue(registry.unregister("test"))
        self.assertIsNone(registry.get("test"))
        self.assertFalse(registry.unregister("nonexistent"))

    def test_get_ready_models(self):
        """测试获取就绪模型"""
        registry = ModelRegistry()
        registry.register(ModelConfig(name="m1", backend="ollama"))
        registry.register(ModelConfig(name="m2", backend="ollama"))

        registry.update_status("m1", ModelStatus.READY)
        ready = registry.get_ready_models()
        self.assertEqual(len(ready), 1)
        self.assertEqual(ready[0].name, "m1")

    def test_record_request(self):
        """测试请求记录"""
        registry = ModelRegistry()
        registry.register(ModelConfig(name="test", backend="ollama"))
        registry.update_status("test", ModelStatus.READY)

        registry.record_request("test", tokens=100, latency_ms=50.0)
        registry.record_request("test", tokens=200, latency_ms=60.0)

        info = registry.get("test")
        self.assertEqual(info.total_requests, 2)
        self.assertEqual(info.total_tokens, 300)
        self.assertTrue(0 < info.avg_latency_ms < 100)

    def test_get_by_capability(self):
        """测试按能力获取模型"""
        registry = ModelRegistry()
        registry.register(ModelConfig(name="coder", backend="ollama", capabilities=["code"]))
        registry.register(ModelConfig(name="chatter", backend="ollama", capabilities=["chat"]))
        registry.update_status("coder", ModelStatus.READY)
        registry.update_status("chatter", ModelStatus.READY)

        code_models = registry.get_by_capability("code")
        self.assertEqual(len(code_models), 1)
        self.assertEqual(code_models[0].name, "coder")

    def test_summary(self):
        """测试摘要"""
        registry = ModelRegistry()
        registry.register(ModelConfig(name="m1", backend="ollama"))
        registry.update_status("m1", ModelStatus.READY)

        summary = registry.get_summary()
        self.assertEqual(summary["total_models"], 1)
        self.assertEqual(summary["ready_models"], 1)


class TestChatMessage(unittest.TestCase):
    """聊天消息测试"""

    def test_from_dict(self):
        """测试字典转换"""
        msg = ChatMessage.from_dict({"role": "user", "content": "Hello"})
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "Hello")

    def test_to_dict(self):
        """测试字典输出"""
        msg = ChatMessage(role="assistant", content="Hi there")
        d = msg.to_dict()
        self.assertEqual(d["role"], "assistant")
        self.assertEqual(d["content"], "Hi there")


class TestRoutingStrategies(unittest.TestCase):
    """路由策略测试"""

    def _make_models(self):
        """创建测试模型列表"""
        models = [
            ModelInfo(name="code-model", backend="ollama", capabilities=["code"], priority=9, context_length=8192),
            ModelInfo(name="chat-model", backend="ollama", capabilities=["chat"], priority=7, context_length=4096),
            ModelInfo(name="reasoning-model", backend="ollama", capabilities=["reasoning"], priority=8, context_length=32768),
        ]
        for m in models:
            m.status = ModelStatus.READY
        return models

    def test_smart_router_code_request(self):
        """测试智能路由 - 代码请求"""
        router = SmartRouter()
        models = self._make_models()
        request = RouteRequest(
            messages=[{"role": "user", "content": "Write a Python function to sort a list"}],
        )
        selected = router.select_model(request, models)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.name, "code-model")

    def test_smart_router_reasoning_request(self):
        """测试智能路由 - 推理请求"""
        router = SmartRouter()
        models = self._make_models()
        request = RouteRequest(
            messages=[{"role": "user", "content": "Please reason step by step to solve this math problem"}],
        )
        selected = router.select_model(request, models)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.name, "reasoning-model")

    def test_smart_router_specific_model(self):
        """测试智能路由 - 指定模型"""
        router = SmartRouter()
        models = self._make_models()
        request = RouteRequest(
            messages=[{"role": "user", "content": "Hello"}],
            requested_model="chat-model",
        )
        selected = router.select_model(request, models)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.name, "chat-model")

    def test_round_robin_router(self):
        """测试轮询路由"""
        router = RoundRobinRouter()
        models = self._make_models()
        request = RouteRequest(messages=[{"role": "user", "content": "test"}])

        names = set()
        for _ in range(6):
            selected = router.select_model(request, models)
            names.add(selected.name)

        self.assertEqual(len(names), 3)  # 应该轮询到所有模型

    def test_priority_router(self):
        """测试优先级路由"""
        router = PriorityRouter()
        models = self._make_models()
        request = RouteRequest(messages=[{"role": "user", "content": "test"}])

        selected = router.select_model(request, models)
        self.assertIsNotNone(selected)
        self.assertEqual(selected.name, "code-model")  # priority=9 最高

    def test_get_router(self):
        """测试路由器工厂"""
        self.assertIsInstance(get_router("smart"), SmartRouter)
        self.assertIsInstance(get_router("round-robin"), RoundRobinRouter)
        self.assertIsInstance(get_router("priority"), PriorityRouter)
        self.assertIsInstance(get_router("unknown"), SmartRouter)  # 默认


class TestRouteRequest(unittest.TestCase):
    """路由请求测试"""

    def test_get_last_user_message(self):
        """测试获取最后用户消息"""
        request = RouteRequest(messages=[
            {"role": "system", "content": "You are helpful"},
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
            {"role": "user", "content": "How are you?"},
        ])
        self.assertEqual(request.get_last_user_message(), "How are you?")

    def test_estimate_tokens(self):
        """测试token估算"""
        request = RouteRequest(messages=[
            {"role": "user", "content": "a" * 4000},
        ])
        self.assertEqual(request.estimate_input_tokens(), 1000)


class TestResourceManager(unittest.TestCase):
    """资源管理器测试"""

    def test_get_system_info(self):
        """测试系统信息获取"""
        manager = ResourceManager()
        info = manager.get_system_info()
        self.assertIn("os", info)
        self.assertIn("python_version", info)

    def test_refresh(self):
        """测试资源刷新"""
        manager = ResourceManager()
        resources = manager.refresh()
        self.assertIsInstance(resources, SystemResources)

    def test_get_resources(self):
        """测试获取资源"""
        manager = ResourceManager()
        resources = manager.get_resources()
        self.assertIsInstance(resources, SystemResources)


if __name__ == "__main__":
    unittest.main(verbosity=2)
