"""
系统信息工具模块
System Information Utility Module
"""

import os
import platform
import subprocess
from typing import Dict, Any


def get_system_info() -> Dict[str, Any]:
    """获取完整的系统信息"""
    info = {
        "os": platform.system(),
        "os_version": platform.version(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "processor": platform.processor() or "Unknown",
        "python_version": platform.python_version(),
        "hostname": platform.node(),
        "cwd": os.getcwd(),
    }

    # 内存信息
    try:
        import psutil
        mem = psutil.virtual_memory()
        info["memory"] = {
            "total_gb": round(mem.total / (1024 ** 3), 2),
            "available_gb": round(mem.available / (1024 ** 3), 2),
            "percent": mem.percent,
        }
    except ImportError:
        info["memory"] = {"note": "Install psutil for memory info"}

    # GPU信息
    info["gpu"] = _get_gpu_info()

    # 磁盘信息
    try:
        import psutil
        disk = psutil.disk_usage("/")
        info["disk"] = {
            "total_gb": round(disk.total / (1024 ** 3), 2),
            "free_gb": round(disk.free / (1024 ** 3), 2),
            "percent": disk.percent,
        }
    except ImportError:
        info["disk"] = {"note": "Install psutil for disk info"}

    return info


def _get_gpu_info() -> Dict[str, Any]:
    """获取GPU信息"""
    gpu_info = {"available": False}

    # 尝试 NVIDIA GPU
    try:
        import pynvml
        pynvml.nvmlInit()
        device_count = pynvml.nvmlDeviceGetCount()
        gpus = []
        for i in range(device_count):
            handle = pynvml.nvmlDeviceGetHandleByIndex(i)
            name = pynvml.nvmlDeviceGetName(handle).decode("utf-8")
            mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
            gpus.append({
                "name": name,
                "memory_total_gb": round(mem.total / (1024 ** 3), 2),
                "memory_free_gb": round(mem.free / (1024 ** 3), 2),
            })
        pynvml.nvmlShutdown()
        gpu_info["available"] = True
        gpu_info["devices"] = gpus
        gpu_info["type"] = "nvidia"
        return gpu_info
    except (ImportError, Exception):
        pass

    # 尝试 Apple Silicon GPU
    if platform.system() == "Darwin":
        try:
            result = subprocess.run(
                ["system_profiler", "SPDisplaysDataType", "-json"],
                capture_output=True, text=True, timeout=5,
            )
            if result.returncode == 0:
                import json
                data = json.loads(result.stdout)
                displays = data.get("SPDisplaysDataType", [])
                if displays:
                    gpu_info["available"] = True
                    gpu_info["type"] = "apple_silicon"
                    gpu_info["devices"] = [
                        {
                            "name": d.get("chipset_model", "Apple GPU"),
                            "metal": d.get("metal", "Unknown"),
                        }
                        for d in displays
                    ]
        except Exception:
            pass

    return gpu_info


def check_backend_available(backend: str) -> Dict[str, Any]:
    """检查推理后端是否可用"""
    result = {"available": False, "version": None, "error": None}

    if backend == "ollama":
        try:
            import aiohttp
            import asyncio

            async def check():
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as s:
                    async with s.get("http://localhost:11434/api/version") as r:
                        if r.status == 200:
                            data = await r.json()
                            return True, data.get("version")
                        return False, None

            loop = asyncio.new_event_loop()
            available, version = loop.run_until_complete(check())
            loop.close()
            result["available"] = available
            result["version"] = version
        except Exception as e:
            result["error"] = str(e)

    elif backend == "llama-cpp":
        try:
            result = {"available": True, "version": "external", "error": None}
        except Exception as e:
            result["error"] = str(e)

    return result
