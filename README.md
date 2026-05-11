# LocalLLM Hub - 跨平台本地LLM模型管理与智能推理路由引擎
# Cross-platform Local LLM Model Management & Intelligent Inference Routing Engine

[![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)]()

> 🌐 **[English](#english)** | 🇨🇳 **[简体中文](#简体中文)** | 🇹🇼 **[繁體中文](#繁體中文)**

---

<a id="简体中文"></a>

# 🎉 简体中文

## 项目介绍

**LocalLLM Hub** 是一款轻量级、跨平台的本地大语言模型（LLM）管理与智能推理路由引擎。灵感来源于当前本地AI推理生态的快速发展（如 ds4 等专用推理引擎的涌现），LocalLLM Hub 致力于解决开发者在本地运行多个LLM模型时面临的**配置复杂、切换繁琐、资源浪费**三大核心痛点。

### 🔥 核心痛点与解决方案

| 痛点 | LocalLLM Hub 解决方案 |
|------|----------------------|
| 🤯 多模型配置复杂，每个模型都需要单独启动服务 | 📦 统一模型仓库管理，一键配置与启动 |
| 🔄 在不同推理后端（Ollama、llama.cpp、vLLM）间切换困难 | 🌉 统一推理接口层，屏蔽后端差异 |
| 💸 同时运行多个模型浪费GPU/内存资源 | 🧠 智能路由引擎，按需加载与卸载模型 |
| 📊 缺乏模型运行状态监控 | 📈 实时资源监控仪表盘 |

### ✨ 自研差异化亮点

- **真正的跨平台**：不绑定特定硬件（如Apple Silicon），支持 Windows、macOS、Linux 全平台
- **多后端适配**：支持 Ollama、llama.cpp、vLLM 等主流推理后端，通过统一接口层屏蔽差异
- **智能路由**：基于模型能力、上下文长度、响应速度的智能请求路由
- **资源感知**：实时监控GPU/内存使用，自动进行模型热加载与卸载
- **OpenAI兼容API**：自动生成 OpenAI 兼容的 API 端点，无缝对接现有工具链
- **零核心依赖**：核心功能纯 Python 实现，仅推理后端需要额外安装

---

## ✨ 核心特性

- 📦 **统一模型仓库** — 集中管理所有本地LLM模型，支持 GGUF、SafeTensors 等主流格式
- 🌉 **多后端适配器** — 插件式后端架构，轻松扩展新的推理引擎支持
- 🧠 **智能路由引擎** — 根据请求特征自动选择最优模型，支持负载均衡与故障转移
- 📊 **实时资源监控** — GPU显存、内存、CPU使用率实时追踪，可视化仪表盘
- 🔌 **OpenAI兼容API** — 自动暴露 `/v1/chat/completions` 等标准端点
- 🔄 **模型热管理** — 按需加载/卸载模型，最大化硬件资源利用率
- 🛡️ **请求限流与队列** — 内置请求队列与并发控制，防止资源过载
- 📝 **完整请求日志** — 记录每次推理请求的详细信息，便于调试与审计
- ⚡ **配置驱动** — YAML 配置文件定义模型、路由规则、资源限制
- 🧪 **内置健康检查** — 自动检测模型可用性与后端健康状态

---

## 🚀 快速开始

### 环境要求

- Python 3.9+
- pip（Python 包管理器）
- 可选：Ollama（用于 Ollama 后端）
- 可选：llama.cpp（用于 llama.cpp 后端）

### 安装

```bash
# 克隆仓库
git clone https://github.com/gitstq/LocalLLM-Hub.git
cd LocalLLM-Hub

# 安装依赖
pip install -r requirements.txt

# 或者使用 pip 直接安装
pip install -e .
```

### 快速启动

```bash
# 启动 Hub 服务器（默认端口 8000）
python -m localllm_hub serve

# 指定配置文件启动
python -m localllm_hub serve --config my_config.yaml

# 查看所有可用命令
python -m localllm_hub --help
```

### 模型管理

```bash
# 列出所有已注册模型
python -m localllm_hub model list

# 添加 Ollama 模型
python -m localllm_hub model add --name my-model --backend ollama --model-id llama3

# 添加 llama.cpp 模型
python -m localllm_hub model add --name my-gguf --backend llama-cpp --model-path /path/to/model.gguf

# 删除模型
python -m localllm_hub model remove --name my-model

# 查看模型状态
python -m localllm_hub model status
```

### 发送推理请求

```bash
# 使用 curl 发送聊天请求（OpenAI 兼容格式）
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "你好，请介绍一下你自己"}],
    "stream": true
  }'

# 查看可用模型列表
curl http://localhost:8000/v1/models

# 健康检查
curl http://localhost:8000/health
```

---

## 📖 详细使用指南

### 配置文件说明

创建 `config.yaml` 文件：

```yaml
server:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  log_level: "INFO"

resource:
  max_gpu_memory_mb: 8192
  max_cpu_memory_mb: 16384
  auto_unload_minutes: 30

router:
  strategy: "smart"  # smart | round-robin | priority
  default_model: "auto"
  fallback_enabled: true

models:
  - name: "llama3-8b"
    backend: "ollama"
    model_id: "llama3:8b"
    capabilities:
      - "chat"
      - "code"
    context_length: 8192
    priority: 10

  - name: "qwen2-7b"
    backend: "ollama"
    model_id: "qwen2:7b"
    capabilities:
      - "chat"
      - "reasoning"
    context_length: 32768
    priority: 8

  - name: "deepseek-coder"
    backend: "llama-cpp"
    model_path: "./models/deepseek-coder.gguf"
    capabilities:
      - "code"
      - "instruct"
    context_length: 16384
    priority: 9
```

### 智能路由策略

LocalLLM Hub 内置三种路由策略：

1. **智能路由（smart）**：根据请求内容自动匹配最合适的模型
   - 代码相关请求 → 优先选择代码能力强的模型
   - 长文本请求 → 选择上下文窗口大的模型
   - 简单对话 → 选择响应速度快的轻量模型

2. **轮询路由（round-robin）**：在多个可用模型间均匀分配请求

3. **优先级路由（priority）**：按配置的优先级选择模型，高优先级模型不可用时降级

### 资源监控仪表盘

```bash
# 启动带监控面板的服务
python -m localllm_hub serve --dashboard

# 访问监控面板
# 浏览器打开 http://localhost:8000/dashboard
```

监控面板展示：
- 📊 各模型 GPU/内存占用
- 📈 请求吞吐量与延迟
- 🔥 热点模型排行
- ⚠️ 资源告警信息

---

## 💡 设计思路与迭代规划

### 设计理念

LocalLLM Hub 的核心设计理念是**"让本地AI推理像使用数据库一样简单"**。正如 Redis 让内存数据存储变得触手可及，我们希望 LocalLLM Hub 让本地LLM推理变得开箱即用。

### 技术选型原因

| 技术选择 | 原因 |
|---------|------|
| Python | AI/ML生态最成熟的语言，开发者基数最大 |
| FastAPI | 高性能异步框架，自带API文档 |
| PyYAML | 人类友好的配置格式 |
| asyncio | 天然适配IO密集型的推理请求调度 |

### 后续迭代计划

- [ ] 🔌 支持 vLLM 后端适配器
- [ ] 📊 Prometheus 指标导出
- [ ] 🔐 API Key 认证与权限管理
- [ ] 🌐 Web 管理界面
- [ ] 📦 模型一键下载与安装
- [ ] 🔄 多节点分布式部署支持
- [ ] 🧪 模型性能基准测试工具

---

## 📦 打包与部署指南

### 作为 Python 包安装

```bash
pip install .
```

### 使用 Docker 部署

```bash
# 构建镜像
docker build -t localllm-hub .

# 运行容器
docker run -d -p 8000:8000 -v ./models:/app/models localllm-hub
```

### systemd 服务（Linux）

```ini
[Unit]
Description=LocalLLM Hub Server
After=network.target

[Service]
Type=simple
User=your-user
ExecStart=/usr/bin/python -m localllm_hub serve --config /etc/localllm-hub/config.yaml
Restart=always

[Install]
WantedBy=multi-user.target
```

---

## 🤝 贡献指南

我们欢迎所有形式的贡献！请遵循以下流程：

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'feat: 添加某个特性'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 创建 Pull Request

提交信息请遵循 Angular 规范：
- `feat:` 新功能
- `fix:` 修复问题
- `docs:` 文档更新
- `refactor:` 代码重构
- `test:` 测试相关
- `chore:` 构建/工具链相关

---

## 📄 开源协议

本项目基于 [MIT License](LICENSE) 开源。

---

<a id="繁體中文"></a>

# 🎉 繁體中文

## 專案介紹

**LocalLLM Hub** 是一款輕量級、跨平台的本地大型語言模型（LLM）管理與智慧推理路由引擎。靈感來源於當前本地AI推理生態的快速發展（如 ds4 等專用推理引擎的湧現），LocalLLM Hub 致力於解決開發者在本地運行多個LLM模型時面臨的**配置複雜、切換繁瑣、資源浪費**三大核心痛點。

### 🔥 核心痛點與解決方案

| 痛點 | LocalLLM Hub 解決方案 |
|------|----------------------|
| 🤯 多模型配置複雜，每個模型都需要單獨啟動服務 | 📦 統一模型倉庫管理，一鍵配置與啟動 |
| 🔄 在不同推理後端（Ollama、llama.cpp、vLLM）間切換困難 | 🌉 統一推理介面層，遮蔽後端差異 |
| 💸 同時運行多個模型浪費GPU/記憶體資源 | 🧠 智慧路由引擎，按需載入與卸載模型 |
| 📊 缺乏模型運行狀態監控 | 📈 即時資源監控儀表板 |

### ✨ 自研差異化亮點

- **真正的跨平台**：不綁定特定硬體（如Apple Silicon），支援 Windows、macOS、Linux 全平台
- **多後端適配**：支援 Ollama、llama.cpp、vLLM 等主流推理後端，透過統一介面層遮蔽差異
- **智慧路由**：基於模型能力、上下文長度、回應速度的智慧請求路由
- **資源感知**：即時監控GPU/記憶體使用，自動進行模型熱載入與卸載
- **OpenAI相容API**：自動產生 OpenAI 相容的 API 端點，無縫對接現有工具鏈
- **零核心依賴**：核心功能純 Python 實現，僅推理後端需要額外安裝

---

## ✨ 核心特性

- 📦 **統一模型倉庫** — 集中管理所有本地LLM模型，支援 GGUF、SafeTensors 等主流格式
- 🌉 **多後端適配器** — 外掛式後端架構，輕鬆擴展新的推理引擎支援
- 🧠 **智慧路由引擎** — 根據請求特徵自動選擇最優模型，支援負載平衡與故障轉移
- 📊 **即時資源監控** — GPU顯存、記憶體、CPU使用率即時追蹤，視覺化儀表板
- 🔌 **OpenAI相容API** — 自動暴露 `/v1/chat/completions` 等標準端點
- 🔄 **模型熱管理** — 按需載入/卸載模型，最大化硬體資源利用率
- 🛡️ **請求限流與佇列** — 內建請求佇列與並發控制，防止資源過載
- 📝 **完整請求日誌** — 記錄每次推理請求的詳細資訊，便於除錯與稽核
- ⚡ **配置驅動** — YAML 配置檔案定義模型、路由規則、資源限制
- 🧪 **內建健康檢查** — 自動偵測模型可用性與後端健康狀態

---

## 🚀 快速開始

### 環境要求

- Python 3.9+
- pip（Python 套件管理器）
- 可選：Ollama（用於 Ollama 後端）
- 可選：llama.cpp（用於 llama.cpp 後端）

### 安裝

```bash
# 克隆倉庫
git clone https://github.com/gitstq/LocalLLM-Hub.git
cd LocalLLM-Hub

# 安裝依賴
pip install -r requirements.txt

# 或者使用 pip 直接安裝
pip install -e .
```

### 快速啟動

```bash
# 啟動 Hub 伺服器（預設連接埠 8000）
python -m localllm_hub serve

# 指定配置檔案啟動
python -m localllm_hub serve --config my_config.yaml

# 查看所有可用命令
python -m localllm_hub --help
```

### 模型管理

```bash
# 列出所有已註冊模型
python -m localllm_hub model list

# 新增 Ollama 模型
python -m localllm_hub model add --name my-model --backend ollama --model-id llama3

# 新增 llama.cpp 模型
python -m localllm_hub model add --name my-gguf --backend llama-cpp --model-path /path/to/model.gguf

# 刪除模型
python -m localllm_hub model remove --name my-model

# 查看模型狀態
python -m localllm_hub model status
```

### 發送推理請求

```bash
# 使用 curl 發送聊天請求（OpenAI 相容格式）
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "你好，請介紹一下你自己"}],
    "stream": true
  }'

# 查看可用模型列表
curl http://localhost:8000/v1/models

# 健康檢查
curl http://localhost:8000/health
```

---

## 📖 詳細使用指南

### 配置檔案說明

建立 `config.yaml` 檔案：

```yaml
server:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  log_level: "INFO"

resource:
  max_gpu_memory_mb: 8192
  max_cpu_memory_mb: 16384
  auto_unload_minutes: 30

router:
  strategy: "smart"
  default_model: "auto"
  fallback_enabled: true

models:
  - name: "llama3-8b"
    backend: "ollama"
    model_id: "llama3:8b"
    capabilities:
      - "chat"
      - "code"
    context_length: 8192
    priority: 10
```

### 智慧路由策略

1. **智慧路由（smart）**：根據請求內容自動匹配最合適的模型
2. **輪詢路由（round-robin）**：在多個可用模型間均勻分配請求
3. **優先級路由（priority）**：按配置的優先級選擇模型，高優先級模型不可用時降級

---

## 💡 設計思路與迭代規劃

### 設計理念

LocalLLM Hub 的核心設計理念是**「讓本地AI推理像使用資料庫一樣簡單」**。正如 Redis 讓記憶體資料儲存變得觸手可及，我們希望 LocalLLM Hub 讓本地LLM推理變得開箱即用。

### 後續迭代計劃

- [ ] 🔌 支援 vLLM 後端適配器
- [ ] 📊 Prometheus 指標匯出
- [ ] 🔐 API Key 認證與權限管理
- [ ] 🌐 Web 管理介面
- [ ] 📦 模型一鍵下載與安裝
- [ ] 🔄 多節點分散式部署支援

---

## 📦 打包與部署指南

### Docker 部署

```bash
docker build -t localllm-hub .
docker run -d -p 8000:8000 -v ./models:/app/models localllm-hub
```

---

## 🤝 貢獻指南

1. Fork 本倉庫
2. 建立特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交變更 (`git commit -m 'feat: 新增某個特性'`)
4. 推送到分支 (`git push origin feature/amazing-feature`)
5. 建立 Pull Request

---

## 📄 開源協議

本專案基於 [MIT License](LICENSE) 開源。

---

<a id="english"></a>

# 🎉 English

## Project Introduction

**LocalLLM Hub** is a lightweight, cross-platform local Large Language Model (LLM) management and intelligent inference routing engine. Inspired by the rapid evolution of local AI inference ecosystems (such as the emergence of specialized engines like ds4), LocalLLM Hub aims to solve the three core pain points developers face when running multiple LLM models locally: **complex configuration, cumbersome switching, and resource waste**.

### 🔥 Pain Points & Solutions

| Pain Point | LocalLLM Hub Solution |
|-----------|----------------------|
| 🤯 Complex multi-model configuration, each model requires a separate service | 📦 Unified model repository with one-click setup |
| 🔄 Difficult switching between inference backends (Ollama, llama.cpp, vLLM) | 🌉 Unified inference interface layer abstracting backend differences |
| 💸 Running multiple models simultaneously wastes GPU/memory resources | 🧠 Intelligent routing engine with on-demand model loading/unloading |
| 📊 Lack of model runtime status monitoring | 📈 Real-time resource monitoring dashboard |

### ✨ Differentiation Highlights

- **True Cross-Platform**: Not tied to specific hardware (e.g., Apple Silicon), supports Windows, macOS, and Linux
- **Multi-Backend Adapters**: Supports Ollama, llama.cpp, vLLM and other mainstream inference backends
- **Intelligent Routing**: Smart request routing based on model capabilities, context length, and response speed
- **Resource-Aware**: Real-time GPU/memory monitoring with automatic model hot-loading and unloading
- **OpenAI-Compatible API**: Auto-generates OpenAI-compatible API endpoints for seamless toolchain integration
- **Zero Core Dependencies**: Core functionality in pure Python; only inference backends require additional installation

---

## ✨ Core Features

- 📦 **Unified Model Registry** — Centralized management of all local LLM models, supporting GGUF, SafeTensors and other mainstream formats
- 🌉 **Multi-Backend Adapters** — Plugin-based backend architecture for easy extension of new inference engines
- 🧠 **Intelligent Routing Engine** — Automatically selects the optimal model based on request characteristics, with load balancing and failover
- 📊 **Real-Time Resource Monitoring** — Live tracking of GPU VRAM, memory, and CPU usage with visual dashboard
- 🔌 **OpenAI-Compatible API** — Auto-exposes standard endpoints like `/v1/chat/completions`
- 🔄 **Model Hot Management** — On-demand loading/unloading to maximize hardware resource utilization
- 🛡️ **Request Rate Limiting & Queuing** — Built-in request queue and concurrency control to prevent resource overload
- 📝 **Complete Request Logging** — Detailed logging of every inference request for debugging and auditing
- ⚡ **Configuration-Driven** — YAML configuration files for models, routing rules, and resource limits
- 🧪 **Built-in Health Checks** — Automatic detection of model availability and backend health status

---

## 🚀 Quick Start

### Requirements

- Python 3.9+
- pip (Python package manager)
- Optional: Ollama (for Ollama backend)
- Optional: llama.cpp (for llama.cpp backend)

### Installation

```bash
# Clone the repository
git clone https://github.com/gitstq/LocalLLM-Hub.git
cd LocalLLM-Hub

# Install dependencies
pip install -r requirements.txt

# Or install directly with pip
pip install -e .
```

### Quick Launch

```bash
# Start the Hub server (default port 8000)
python -m localllm_hub serve

# Start with a custom config file
python -m localllm_hub serve --config my_config.yaml

# View all available commands
python -m localllm_hub --help
```

### Model Management

```bash
# List all registered models
python -m localllm_hub model list

# Add an Ollama model
python -m localllm_hub model add --name my-model --backend ollama --model-id llama3

# Add a llama.cpp model
python -m localllm_hub model add --name my-gguf --backend llama-cpp --model-path /path/to/model.gguf

# Remove a model
python -m localllm_hub model remove --name my-model

# Check model status
python -m localllm_hub model status
```

### Sending Inference Requests

```bash
# Send a chat request using curl (OpenAI-compatible format)
curl http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "auto",
    "messages": [{"role": "user", "content": "Hello, introduce yourself"}],
    "stream": true
  }'

# List available models
curl http://localhost:8000/v1/models

# Health check
curl http://localhost:8000/health
```

---

## 📖 Detailed Usage Guide

### Configuration File

Create a `config.yaml` file:

```yaml
server:
  host: "0.0.0.0"
  port: 8000
  workers: 4
  log_level: "INFO"

resource:
  max_gpu_memory_mb: 8192
  max_cpu_memory_mb: 16384
  auto_unload_minutes: 30

router:
  strategy: "smart"  # smart | round-robin | priority
  default_model: "auto"
  fallback_enabled: true

models:
  - name: "llama3-8b"
    backend: "ollama"
    model_id: "llama3:8b"
    capabilities:
      - "chat"
      - "code"
    context_length: 8192
    priority: 10

  - name: "qwen2-7b"
    backend: "ollama"
    model_id: "qwen2:7b"
    capabilities:
      - "chat"
      - "reasoning"
    context_length: 32768
    priority: 8
```

### Routing Strategies

LocalLLM Hub includes three routing strategies:

1. **Smart Routing**: Automatically matches the best model based on request content
   - Code-related requests → Models with strong coding capabilities
   - Long-text requests → Models with larger context windows
   - Simple conversations → Lightweight models with fast response

2. **Round-Robin**: Evenly distributes requests across available models

3. **Priority**: Selects models by configured priority, with automatic fallback

### Resource Monitoring Dashboard

```bash
# Start server with monitoring dashboard
python -m localllm_hub serve --dashboard

# Access the dashboard
# Open http://localhost:8000/dashboard in your browser
```

---

## 💡 Design Philosophy & Roadmap

### Design Philosophy

The core design philosophy of LocalLLM Hub is **"Making local AI inference as simple as using a database"**. Just as Redis made in-memory data storage accessible to everyone, we want LocalLLM Hub to make local LLM inference ready out of the box.

### Technology Choices

| Choice | Reason |
|--------|--------|
| Python | Most mature AI/ML ecosystem with the largest developer base |
| FastAPI | High-performance async framework with built-in API documentation |
| PyYAML | Human-friendly configuration format |
| asyncio | Naturally suited for I/O-intensive inference request scheduling |

### Roadmap

- [ ] 🔌 vLLM backend adapter support
- [ ] 📊 Prometheus metrics export
- [ ] 🔐 API Key authentication & access control
- [ ] 🌐 Web management UI
- [ ] 📦 One-click model download & installation
- [ ] 🔄 Multi-node distributed deployment support
- [ ] 🧪 Model performance benchmarking tool

---

## 📦 Packaging & Deployment

### Install as Python Package

```bash
pip install .
```

### Docker Deployment

```bash
# Build image
docker build -t localllm-hub .

# Run container
docker run -d -p 8000:8000 -v ./models:/app/models localllm-hub
```

### systemd Service (Linux)

```ini
[Unit]
Description=LocalLLM Hub Server
After=network.target

[Service]
Type=simple
User=your-user
ExecStart=/usr/bin/python -m localllm_hub serve --config /etc/localllm-hub/config.yaml
Restart=always

[Install]
WantedBy=multi-user.target
```

---

## 🤝 Contributing

Contributions of all forms are welcome! Please follow this workflow:

1. Fork this repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'feat: add some feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Create a Pull Request

Commit messages should follow the Angular convention:
- `feat:` New feature
- `fix:` Bug fix
- `docs:` Documentation update
- `refactor:` Code refactoring
- `test:` Test-related changes
- `chore:` Build/tooling changes

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
