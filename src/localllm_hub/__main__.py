"""
LocalLLM Hub CLI - 命令行入口
LocalLLM Hub CLI - Command Line Entry Point
"""

import sys
import argparse
import asyncio
import logging

from . import __version__
from .core.config import HubConfig, ModelConfig
from .core.registry import ModelRegistry
from .core.resource import ResourceManager
from .routers.router import InferenceRouter
from .servers.server import HubServer
from .utils.logger import setup_logger
from .utils.system import get_system_info, check_backend_available


logger = setup_logger("localllm_hub")


def create_parser() -> argparse.ArgumentParser:
    """创建CLI参数解析器"""
    parser = argparse.ArgumentParser(
        prog="localllm_hub",
        description="🤖 LocalLLM Hub - Cross-platform Local LLM Model Management & Intelligent Inference Routing Engine",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # serve 命令
    serve_parser = subparsers.add_parser("serve", help="Start the Hub server")
    serve_parser.add_argument(
        "--config", "-c",
        type=str,
        default="config.yaml",
        help="Path to configuration file (default: config.yaml)",
    )
    serve_parser.add_argument("--host", type=str, help="Server host address")
    serve_parser.add_argument("--port", type=int, help="Server port")
    serve_parser.add_argument("--dashboard", action="store_true", help="Enable monitoring dashboard")
    serve_parser.add_argument("--log-level", type=str, choices=["DEBUG", "INFO", "WARNING", "ERROR"])

    # model 命令
    model_parser = subparsers.add_parser("model", help="Model management commands")
    model_sub = model_parser.add_subparsers(dest="model_command")

    # model list
    model_sub.add_parser("list", help="List all registered models")

    # model add
    model_add = model_sub.add_parser("add", help="Add a new model")
    model_add.add_argument("--name", "-n", type=str, required=True, help="Model name")
    model_add.add_argument("--backend", "-b", type=str, required=True, choices=["ollama", "llama-cpp"], help="Backend type")
    model_add.add_argument("--model-id", type=str, help="Model ID (for Ollama)")
    model_add.add_argument("--model-path", type=str, help="Model file path (for llama.cpp)")
    model_add.add_argument("--capabilities", type=str, nargs="+", default=["chat"], help="Model capabilities")
    model_add.add_argument("--context-length", type=int, default=4096, help="Context window length")
    model_add.add_argument("--priority", type=int, default=5, help="Model priority (1-10)")
    model_add.add_argument("--config", "-c", type=str, default="config.yaml", help="Config file path")

    # model remove
    model_remove = model_sub.add_parser("remove", help="Remove a model")
    model_remove.add_argument("--name", "-n", type=str, required=True, help="Model name")
    model_remove.add_argument("--config", "-c", type=str, default="config.yaml", help="Config file path")

    # model status
    model_sub.add_parser("status", help="Show model status")

    # info 命令
    subparsers.add_parser("info", help="Show system information")

    # check 命令
    subparsers.add_parser("check", help="Check backend availability")

    # init 命令
    init_parser = subparsers.add_parser("init", help="Initialize a default configuration file")
    init_parser.add_argument("--output", "-o", type=str, default="config.yaml", help="Output file path")

    return parser


async def cmd_serve(args):
    """启动服务器"""
    # 加载配置
    config = HubConfig.from_yaml(args.config)

    # 命令行参数覆盖
    if args.host:
        config.server.host = args.host
    if args.port:
        config.server.port = args.port
    if args.dashboard:
        config.server.dashboard_enabled = True
    if args.log_level:
        config.server.log_level = args.log_level

    logger.info("🤖 LocalLLM Hub starting...")
    logger.info(f"   Host: {config.server.host}:{config.server.port}")
    logger.info(f"   Config: {args.config}")
    logger.info(f"   Router: {config.router.strategy}")
    logger.info(f"   Models: {len(config.models)} registered")

    # 初始化组件
    registry = ModelRegistry()
    resource_manager = ResourceManager(
        max_gpu_memory_mb=config.resource.max_gpu_memory_mb,
        max_cpu_memory_mb=config.resource.max_cpu_memory_mb,
    )
    router = InferenceRouter(config, registry)
    server = HubServer(config, registry, resource_manager, router)

    # 启动资源监控
    resource_manager.start_monitoring(interval_seconds=5.0)
    logger.info("✅ Resource monitoring started")

    # 初始化服务器
    await server.initialize()
    logger.info("✅ Server initialized successfully")

    # 启动服务器（阻塞）
    server.run()


async def cmd_model_list(args):
    """列出所有模型"""
    config = HubConfig.from_yaml("config.yaml")
    registry = ModelRegistry()

    for mc in config.models:
        registry.register(mc)

    models = registry.get_all()
    if not models:
        print("📋 No models registered. Use 'model add' to add models.")
        return

    print(f"\n📋 Registered Models ({len(models)}):\n")
    print(f"  {'Name':<20} {'Backend':<12} {'Status':<12} {'Ctx':<8} {'Priority':<8} {'Capabilities'}")
    print(f"  {'-'*20} {'-'*12} {'-'*12} {'-'*8} {'-'*8} {'-'*20}")
    for m in models:
        caps = ", ".join(m.capabilities)
        print(f"  {m.name:<20} {m.backend:<12} {m.status.value:<12} {m.context_length:<8} {m.priority:<8} {caps}")
    print()


async def cmd_model_add(args):
    """添加模型"""
    config = HubConfig.from_yaml(args.config)

    model_config = ModelConfig(
        name=args.name,
        backend=args.backend,
        model_id=args.model_id,
        model_path=args.model_path,
        capabilities=args.capabilities,
        context_length=args.context_length,
        priority=args.priority,
    )

    config.add_model_config(model_config)
    config.to_yaml(args.config)
    print(f"✅ Model '{args.name}' added to {args.config}")


async def cmd_model_remove(args):
    """移除模型"""
    config = HubConfig.from_yaml(args.config)

    if config.remove_model_config(args.name):
        config.to_yaml(args.config)
        print(f"✅ Model '{args.name}' removed from {args.config}")
    else:
        print(f"❌ Model '{args.name}' not found")


async def cmd_model_status(args):
    """显示模型状态"""
    config = HubConfig.from_yaml("config.yaml")
    registry = ModelRegistry()

    for mc in config.models:
        registry.register(mc)

    summary = registry.get_summary()
    print(f"\n📊 Model Registry Summary:")
    print(f"   Total Models: {summary['total_models']}")
    print(f"   Ready Models: {summary['ready_models']}")
    print(f"   Total Requests: {summary['total_requests']}")
    print(f"   Total Tokens: {summary['total_tokens']:,}")
    print(f"   Total Memory: {summary['total_memory_mb']:.1f} MB")
    print()


async def cmd_info(args):
    """显示系统信息"""
    info = get_system_info()
    print(f"\n🖥️  System Information:")
    print(f"   OS: {info['os']} {info['os_release']}")
    print(f"   Architecture: {info['architecture']}")
    print(f"   Processor: {info['processor']}")
    print(f"   Python: {info['python_version']}")
    if "memory" in info and "total_gb" in info["memory"]:
        mem = info["memory"]
        print(f"   Memory: {mem['total_gb']} GB ({mem['percent']}% used)")
    gpu = info.get("gpu", {})
    if gpu.get("available"):
        for dev in gpu.get("devices", []):
            print(f"   GPU: {dev.get('name', 'Unknown')}")
    else:
        print(f"   GPU: Not detected")
    print()


async def cmd_check(args):
    """检查后端可用性"""
    print(f"\n🔍 Checking backend availability...\n")

    backends = ["ollama", "llama-cpp"]
    for backend in backends:
        result = check_backend_available(backend)
        status = "✅ Available" if result["available"] else "❌ Not available"
        version = f" (v{result['version']})" if result.get("version") else ""
        error = f" - {result['error']}" if result.get("error") else ""
        print(f"   {backend:<12} {status}{version}{error}")
    print()


async def cmd_init(args):
    """初始化默认配置"""
    default_config = HubConfig()
    default_config.to_yaml(args.output)
    print(f"✅ Default configuration written to {args.output}")
    print(f"   Edit the file to add your models, then run: python -m localllm_hub serve")


def main():
    """CLI主入口"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # 异步命令映射
    async_commands = {
        "serve": cmd_serve,
        "model": None,  # 需要子命令
        "info": cmd_info,
        "check": cmd_check,
        "init": cmd_init,
    }

    if args.command == "model":
        model_commands = {
            "list": cmd_model_list,
            "add": cmd_model_add,
            "remove": cmd_model_remove,
            "status": cmd_model_status,
        }
        handler = model_commands.get(args.model_command)
        if handler:
            asyncio.run(handler(args))
        else:
            # 显示model子命令帮助
            sub = parser._subparsers._group_actions[0].choices["model"]
            sub.print_help()
    elif args.command in async_commands:
        handler = async_commands[args.command]
        if asyncio.iscoroutinefunction(handler):
            asyncio.run(handler(args))
        else:
            handler(args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
