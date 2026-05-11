"""
HTTP服务器模块 - 提供OpenAI兼容的API端点
HTTP Server Module - Provides OpenAI-compatible API endpoints
"""

import json
import time
import asyncio
import logging
from typing import Dict, Any, Optional

from ..core.config import HubConfig
from ..core.registry import ModelRegistry
from ..core.resource import ResourceManager
from ..routers.router import InferenceRouter

logger = logging.getLogger(__name__)


class HubServer:
    """Hub HTTP 服务器 - 提供OpenAI兼容的REST API"""

    def __init__(
        self,
        config: HubConfig,
        registry: ModelRegistry,
        resource_manager: ResourceManager,
        router: InferenceRouter,
    ):
        self._config = config
        self._registry = registry
        self._resource_manager = resource_manager
        self._router = router
        self._app: Optional[Any] = None
        self._server: Optional[Any] = None

    async def initialize(self):
        """初始化服务器"""
        await self._router.initialize()
        self._create_app()
        logger.info(
            f"Hub server initialized on {self._config.server.host}:{self._config.server.port}"
        )

    def _create_app(self):
        """创建FastAPI应用"""
        try:
            import fastapi
            from fastapi import FastAPI, Request, HTTPException
            from fastapi.responses import StreamingResponse, JSONResponse
            from fastapi.middleware.cors import CORSMiddleware
            import uvicorn

            app = FastAPI(
                title="LocalLLM Hub",
                description="Cross-platform Local LLM Model Management & Intelligent Inference Routing Engine",
                version="1.0.0",
            )

            # CORS
            if self._config.server.cors_enabled:
                app.add_middleware(
                    CORSMiddleware,
                    allow_origins=["*"],
                    allow_credentials=True,
                    allow_methods=["*"],
                    allow_headers=["*"],
                )

            # ========== 路由定义 ==========

            @app.get("/health")
            async def health_check():
                """健康检查端点"""
                resources = self._resource_manager.get_resources()
                return {
                    "status": "healthy",
                    "version": "1.0.0",
                    "uptime": time.time(),
                    "system": resources.to_dict(),
                    "models": {
                        "total": len(self._registry.get_all()),
                        "ready": len(self._registry.get_ready_models()),
                    },
                }

            @app.get("/v1/models")
            async def list_models():
                """列出所有可用模型（OpenAI兼容格式）"""
                models = self._router.get_available_models()
                return {
                    "object": "list",
                    "data": [
                        {
                            "id": m["name"],
                            "object": "model",
                            "created": int(m.get("loaded_at", 0)),
                            "owned_by": m["backend"],
                            "capability": m["capabilities"],
                            "context_length": m["context_length"],
                            "status": m["status"],
                        }
                        for m in models
                    ],
                }

            @app.get("/v1/models/{model_name}")
            async def get_model(model_name: str):
                """获取指定模型信息"""
                info = self._registry.get(model_name)
                if not info:
                    raise HTTPException(status_code=404, detail=f"Model '{model_name}' not found")
                return info.to_dict()

            @app.post("/v1/chat/completions")
            async def chat_completions(request: Request):
                """聊天补全端点（OpenAI兼容）"""
                try:
                    body = await request.json()
                except json.JSONDecodeError:
                    raise HTTPException(status_code=400, detail="Invalid JSON body")

                model = body.get("model", "auto")
                messages = body.get("messages", [])
                max_tokens = body.get("max_tokens", 2048)
                temperature = body.get("temperature", 0.7)
                stream = body.get("stream", False)
                tools = body.get("tools")

                if not messages:
                    raise HTTPException(status_code=400, detail="Messages are required")

                if stream:
                    return StreamingResponse(
                        self._stream_response(
                            messages, model, max_tokens, temperature, tools
                        ),
                        media_type="text/event-stream",
                    )

                result = await self._router.chat(
                    messages=messages,
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=False,
                    tools=tools,
                )

                return {
                    "id": f"chatcmpl-{int(time.time() * 1000)}",
                    "object": "chat.completion",
                    "created": int(time.time()),
                    "model": result.model,
                    "choices": [
                        {
                            "index": 0,
                            "message": {
                                "role": "assistant",
                                "content": result.content,
                            },
                            "finish_reason": result.finish_reason,
                        }
                    ],
                    "usage": result.usage,
                }

            @app.post("/v1/completions")
            async def completions(request: Request):
                """文本补全端点（OpenAI兼容）"""
                try:
                    body = await request.json()
                except json.JSONDecodeError:
                    raise HTTPException(status_code=400, detail="Invalid JSON body")

                prompt = body.get("prompt", "")
                model = body.get("model", "auto")
                max_tokens = body.get("max_tokens", 2048)
                temperature = body.get("temperature", 0.7)
                stream = body.get("stream", False)

                messages = [{"role": "user", "content": prompt}]

                if stream:
                    return StreamingResponse(
                        self._stream_response(
                            messages, model, max_tokens, temperature
                        ),
                        media_type="text/event-stream",
                    )

                result = await self._router.chat(
                    messages=messages,
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )

                return {
                    "id": f"cmpl-{int(time.time() * 1000)}",
                    "object": "text_completion",
                    "created": int(time.time()),
                    "model": result.model,
                    "choices": [
                        {
                            "index": 0,
                            "text": result.content,
                            "finish_reason": result.finish_reason,
                        }
                    ],
                    "usage": result.usage,
                }

            @app.get("/stats")
            async def get_stats():
                """获取Hub统计信息"""
                return self._router.get_stats()

            @app.get("/dashboard")
            async def dashboard():
                """资源监控仪表盘（HTML）"""
                return self._generate_dashboard_html()

            self._app = app

        except ImportError:
            logger.warning(
                "FastAPI/uvicorn not installed. "
                "Install with: pip install fastapi uvicorn"
            )
            self._app = None

    async def _stream_response(self, messages, model, max_tokens, temperature, tools=None):
        """生成SSE流式响应"""
        try:
            async for chunk in self._router.chat_stream(
                messages=messages,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                tools=tools,
            ):
                data = {
                    "id": f"chatcmpl-{int(time.time() * 1000)}",
                    "object": "chat.completion.chunk",
                    "created": int(time.time()),
                    "model": model,
                    "choices": [
                        {
                            "index": 0,
                            "delta": {"content": chunk},
                            "finish_reason": None,
                        }
                    ],
                }
                yield f"data: {json.dumps(data)}\n\n"

            # 发送结束标记
            final_data = {
                "id": f"chatcmpl-{int(time.time() * 1000)}",
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {},
                        "finish_reason": "stop",
                    }
                ],
            }
            yield f"data: {json.dumps(final_data)}\n\n"
            yield "data: [DONE]\n\n"
        except Exception as e:
            error_data = {"error": str(e)}
            yield f"data: {json.dumps(error_data)}\n\n"

    def _generate_dashboard_html(self) -> Dict[str, Any]:
        """生成监控仪表盘HTML"""
        from fastapi.responses import HTMLResponse

        resources = self._resource_manager.get_resources()
        stats = self._router.get_stats()
        models = self._registry.get_all()

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LocalLLM Hub Dashboard</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f172a; color: #e2e8f0; padding: 24px; }}
        .header {{ text-align: center; margin-bottom: 32px; }}
        .header h1 {{ font-size: 28px; color: #38bdf8; }}
        .header p {{ color: #94a3b8; margin-top: 8px; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; max-width: 1200px; margin: 0 auto; }}
        .card {{ background: #1e293b; border-radius: 12px; padding: 20px; border: 1px solid #334155; }}
        .card h2 {{ font-size: 16px; color: #38bdf8; margin-bottom: 16px; display: flex; align-items: center; gap: 8px; }}
        .stat {{ display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #334155; }}
        .stat:last-child {{ border-bottom: none; }}
        .stat-label {{ color: #94a3b8; }}
        .stat-value {{ font-weight: 600; }}
        .status-ready {{ color: #4ade80; }}
        .status-error {{ color: #f87171; }}
        .status-registered {{ color: #fbbf24; }}
        .progress-bar {{ background: #334155; border-radius: 4px; height: 8px; margin-top: 4px; }}
        .progress-fill {{ background: #38bdf8; border-radius: 4px; height: 100%; transition: width 0.3s; }}
        .model-card {{ margin-bottom: 12px; padding: 12px; background: #0f172a; border-radius: 8px; }}
        .refresh {{ text-align: center; margin-top: 24px; }}
        .refresh button {{ background: #38bdf8; color: #0f172a; border: none; padding: 8px 24px; border-radius: 6px; cursor: pointer; font-weight: 600; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🤖 LocalLLM Hub Dashboard</h1>
        <p>Cross-platform Local LLM Management & Routing Engine</p>
    </div>
    <div class="grid">
        <div class="card">
            <h2>📊 System Resources</h2>
            <div class="stat">
                <span class="stat-label">CPU Usage</span>
                <span class="stat-value">{resources.cpu_percent}%</span>
            </div>
            <div class="progress-bar"><div class="progress-fill" style="width: {resources.cpu_percent}%"></div></div>
            <div class="stat" style="margin-top: 12px;">
                <span class="stat-label">Memory</span>
                <span class="stat-value">{resources.memory_used_mb:.0f} / {resources.memory_total_mb:.0f} MB ({resources.memory_percent:.0f}%)</span>
            </div>
            <div class="progress-bar"><div class="progress-fill" style="width: {resources.memory_percent}%"></div></div>
            {"<div class='stat' style='margin-top: 12px;'><span class='stat-label'>GPU</span><span class='stat-value'>" + resources.gpu_name + f" ({resources.gpu_memory_used_mb:.0f}/{resources.gpu_memory_total_mb:.0f} MB)</span></div>" if resources.gpu_available else "<div class='stat' style='margin-top: 12px;'><span class='stat-label'>GPU</span><span class='stat-value'>Not Available</span></div>"}
        </div>
        <div class="card">
            <h2>📈 Hub Statistics</h2>
            <div class="stat">
                <span class="stat-label">Total Requests</span>
                <span class="stat-value">{stats['stats']['total_requests']}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Successful</span>
                <span class="stat-value status-ready">{stats['stats']['successful_requests']}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Failed</span>
                <span class="stat-value status-error">{stats['stats']['failed_requests']}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Total Tokens</span>
                <span class="stat-value">{stats['stats']['total_tokens']:,}</span>
            </div>
            <div class="stat">
                <span class="stat-label">Avg Latency</span>
                <span class="stat-value">{stats['stats']['avg_latency_ms']:.1f} ms</span>
            </div>
            <div class="stat">
                <span class="stat-label">Router Strategy</span>
                <span class="stat-value">{stats['router_strategy']}</span>
            </div>
        </div>
        <div class="card">
            <h2>🤖 Models ({len(models)})</h2>
            {"".join(f"<div class='model-card'><div style='display:flex;justify-content:space-between;'><strong>{m.name}</strong><span class='status-{m.status.value}'>{m.status.value}</span></div><div style='color:#94a3b8;font-size:12px;margin-top:4px;'>{m.backend} | ctx: {m.context_length} | reqs: {m.total_requests}</div></div>" for m in models) if models else "<p style='color:#94a3b8;'>No models registered</p>"}
        </div>
    </div>
    <div class="refresh">
        <button onclick="location.reload()">🔄 Refresh</button>
    </div>
</body>
</html>"""
        return HTMLResponse(content=html)

    def run(self):
        """启动服务器"""
        if not self._app:
            logger.error("Server not initialized. Call initialize() first.")
            return

        try:
            import uvicorn
            uvicorn.run(
                self._app,
                host=self._config.server.host,
                port=self._config.server.port,
                workers=1,
                log_level=self._config.server.log_level.lower(),
            )
        except ImportError:
            logger.error("uvicorn not installed. Install with: pip install uvicorn")
        except Exception as e:
            logger.error(f"Failed to start server: {e}")
