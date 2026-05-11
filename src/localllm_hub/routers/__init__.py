"""路由模块初始化"""
from .router import InferenceRouter
from .strategies import SmartRouter, RoundRobinRouter, PriorityRouter

__all__ = ["InferenceRouter", "SmartRouter", "RoundRobinRouter", "PriorityRouter"]
