"""
资源管理模块 - 监控系统资源使用情况
Resource Management Module - Monitors system resource usage
"""

import os
import platform
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, Callable


@dataclass
class SystemResources:
    """系统资源快照"""
    cpu_percent: float = 0.0
    memory_total_mb: float = 0.0
    memory_used_mb: float = 0.0
    memory_percent: float = 0.0
    gpu_available: bool = False
    gpu_name: str = ""
    gpu_memory_total_mb: float = 0.0
    gpu_memory_used_mb: float = 0.0
    gpu_memory_percent: float = 0.0
    gpu_utilization: float = 0.0
    disk_free_gb: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "cpu_percent": round(self.cpu_percent, 1),
            "memory": {
                "total_mb": round(self.memory_total_mb, 1),
                "used_mb": round(self.memory_used_mb, 1),
                "percent": round(self.memory_percent, 1),
            },
            "gpu": {
                "available": self.gpu_available,
                "name": self.gpu_name,
                "memory_total_mb": round(self.gpu_memory_total_mb, 1),
                "memory_used_mb": round(self.gpu_memory_used_mb, 1),
                "memory_percent": round(self.gpu_memory_percent, 1),
                "utilization": round(self.gpu_utilization, 1),
            },
            "disk_free_gb": round(self.disk_free_gb, 2),
        }


class ResourceManager:
    """资源管理器 - 监控和管理系统资源"""

    def __init__(self, max_gpu_memory_mb: int = 8192, max_cpu_memory_mb: int = 16384):
        self._max_gpu_memory_mb = max_gpu_memory_mb
        self._max_cpu_memory_mb = max_cpu_memory_mb
        self._current_resources = SystemResources()
        self._lock = threading.Lock()
        self._callbacks: list = []
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None

    def get_system_info(self) -> Dict[str, str]:
        """获取系统基本信息"""
        return {
            "os": platform.system(),
            "os_version": platform.version(),
            "os_release": platform.release(),
            "architecture": platform.machine(),
            "processor": platform.processor(),
            "python_version": platform.python_version(),
            "hostname": platform.node(),
        }

    def refresh(self) -> SystemResources:
        """刷新资源信息"""
        with self._lock:
            self._current_resources = self._collect_resources()
            return self._current_resources

    def get_resources(self) -> SystemResources:
        """获取当前资源快照"""
        with self._lock:
            return self._current_resources

    def get_available_gpu_memory_mb(self) -> float:
        """获取可用GPU显存"""
        res = self.get_resources()
        if res.gpu_available:
            return res.gpu_memory_total_mb - res.gpu_memory_used_mb
        return 0.0

    def get_available_cpu_memory_mb(self) -> float:
        """获取可用CPU内存"""
        res = self.get_resources()
        return res.memory_total_mb - res.memory_used_mb

    def can_load_model(self, required_memory_mb: float, use_gpu: bool = True) -> tuple:
        """检查是否有足够资源加载模型"""
        res = self.get_resources()
        if use_gpu and res.gpu_available:
            available = res.gpu_memory_total_mb - res.gpu_memory_used_mb
            if required_memory_mb > available:
                return False, f"GPU memory insufficient: need {required_memory_mb:.0f}MB, available {available:.0f}MB"
        else:
            available = res.memory_total_mb - res.memory_used_mb
            if required_memory_mb > available:
                return False, f"CPU memory insufficient: need {required_memory_mb:.0f}MB, available {available:.0f}MB"
        return True, "OK"

    def on_threshold_exceeded(self, callback: Callable[[str, float], None]):
        """注册资源阈值超限回调"""
        self._callbacks.append(callback)

    def _collect_resources(self) -> SystemResources:
        """收集系统资源信息"""
        resources = SystemResources()

        # CPU和内存信息
        try:
            import psutil
            resources.cpu_percent = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory()
            resources.memory_total_mb = mem.total / (1024 * 1024)
            resources.memory_used_mb = mem.used / (1024 * 1024)
            resources.memory_percent = mem.percent

            # 磁盘信息
            disk = psutil.disk_usage("/")
            resources.disk_free_gb = disk.free / (1024 ** 3)
        except ImportError:
            # psutil 不可用时使用基本方法
            resources.memory_percent = 0.0

        # GPU信息
        self._collect_gpu_info(resources)

        return resources

    def _collect_gpu_info(self, resources: SystemResources):
        """收集GPU信息"""
        try:
            # 尝试使用 pynvml 获取 NVIDIA GPU 信息
            import pynvml
            pynvml.nvmlInit()
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            resources.gpu_available = True
            resources.gpu_name = pynvml.nvmlDeviceGetName(handle).decode("utf-8")
            mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
            resources.gpu_memory_total_mb = mem_info.total / (1024 * 1024)
            resources.gpu_memory_used_mb = mem_info.used / (1024 * 1024)
            resources.gpu_memory_percent = (mem_info.used / mem_info.total) * 100
            util = pynvml.nvmlDeviceGetUtilizationRates(handle)
            resources.gpu_utilization = util.gpu
            pynvml.nvmlShutdown()
        except (ImportError, Exception):
            # 尝试 macOS GPU 信息
            if platform.system() == "Darwin":
                self._collect_macos_gpu_info(resources)

    def _collect_macos_gpu_info(self, resources: SystemResources):
        """收集 macOS Apple Silicon GPU 信息"""
        try:
            import subprocess
            result = subprocess.run(
                ["system_profiler", "SPDisplaysDataType", "-json"],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                import json
                data = json.loads(result.stdout)
                displays = data.get("SPDisplaysDataType", [])
                if displays:
                    gpu = displays[0]
                    resources.gpu_available = True
                    resources.gpu_name = gpu.get("chipset_model", "Apple GPU")
                    vram = gpu.get("vram", "0 MB")
                    try:
                        resources.gpu_memory_total_mb = int(vram.replace(" MB", "").replace(",", ""))
                    except ValueError:
                        resources.gpu_memory_total_mb = 0.0
        except (ImportError, Exception):
            pass

    def start_monitoring(self, interval_seconds: float = 5.0):
        """启动资源监控"""
        if self._monitoring:
            return
        self._monitoring = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            args=(interval_seconds,),
            daemon=True,
        )
        self._monitor_thread.start()

    def stop_monitoring(self):
        """停止资源监控"""
        self._monitoring = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=10)

    def _monitor_loop(self, interval: float):
        """监控循环"""
        while self._monitoring:
            try:
                self.refresh()
            except Exception:
                pass
            time.sleep(interval)
