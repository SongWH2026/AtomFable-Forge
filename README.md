# Genesis Core

自进化元软件平台底层骨架：**Tauri 2 (Rust)** + **Vue 3 (Vite + Tailwind CSS)** + **Embedded Python (FastAPI)**。

**产品与路线文档**：[docs/GENESIS_蓝图.md](docs/GENESIS_蓝图.md) · 入口索引：[我的意图.md](我的意图.md)

## 架构

| 层 | 技术 | 职责 |
|---|---|---|
| 宿主外壳 | Tauri 2 | 桌面窗口、Rust 侧车管理、文件沙箱 |
| 前端 | Vue 3 + Vite + Tailwind 4 | UI、Axios 调用 Python API |
| 后端侧车 | FastAPI + Uvicorn | `/health` 及后续业务 API |
| 文件沙箱 | `app_sandbox/` | 唯一允许读写的物理目录 |

## 一键启动

```bash
npm install
npm run start
```

等价于：准备 Python 虚拟环境 → 启动 Vite → Tauri 拉起窗口并**自动在后台启动 FastAPI**（`127.0.0.1:18765`）。

开发时也可分步：

```bash
npm run setup:python   # 创建 .venv 并安装 requirements.txt
npm run tauri dev
```

## 文件沙箱与安全

- 项目根目录 `app_sandbox/` 为唯一数据区。
- `src-tauri/build.rs` 在编译时根据**绝对路径**生成 `capabilities/sandbox-fs.json`，将 `fs:scope` 限定为 `app_sandbox/**`，禁止访问系统其他目录。
- 前端通过 `@tauri-apps/plugin-fs` 读写时，路径必须在沙箱范围内（示例见 `App.vue` 探测逻辑）。

## Python API

- 模块：`backend/main.py`
- 健康检查：`GET http://127.0.0.1:18765/health`
- 前端客户端：`src/api/client.ts`（Axios）

## Dynamic Agent Factory（AI 编译流水线）

闭环：**用户需求 → 赛博 CEO 动态建组 → Coder 生成 → Tester 纠错 → 热部署**

| 端点 | 说明 |
|------|------|
| `POST /genesis/factory/config` | 配置 OpenAI / DeepSeek API Key |
| `POST /genesis/factory/run` | 启动流水线（默认后台 async） |
| `GET /genesis/factory/runs/{run_id}` | 查询运行状态与日志 |
| `GET /genesis/ui/schema/version` | 前端轮询 UI 版本并刷新 |

未配置 Key 时使用 **MOCK** 模式，可离线演示全流程。

环境变量（可选）：`GENESIS_LLM_PROVIDER`、`GENESIS_LLM_API_KEY`、`GENESIS_LLM_MODEL`

## Genesis IDE（阶段五 · 引擎通用能力）

启动后默认进入 **IDE 工作台**（整窗由 UI Schema 驱动，非「上工厂 + 下预览」）：

| 区域 | 能力 |
|------|------|
| 左栏 `FileTree` | 浏览/打开 `app_sandbox/` 内文件 |
| 中栏 `MonacoBox` | 编辑并保存沙箱源码 |
| 右栏 `EvolutionConsole` | 大白话需求 → 赛博 CEO 流水线（`/genesis/ide/evolve`） |
| 工具栏 | 保存、刷新文件树、**全屏 · 进化产物** / **返回 IDE** |

| 端点 | 说明 |
|------|------|
| `GET /genesis/ide/files` | 沙箱文件树 |
| `GET /genesis/ide/file?path=` | 读文件 |
| `POST /genesis/ide/save` | 写文件 |
| `POST /genesis/ide/evolve` | IDE 内触发进化流水线 |
| `POST /genesis/engine/shell` | 切换 `ide` / `product` 壳层 |

流水线成功后产物登记在引擎内；仍在 IDE 时可点「全屏 · 进化产物」预览 Coder 交付的 UI。右上角 **引擎设置** 抽屉保留 LLM 配置与备用工厂入口。

### P0 可信进化（快照 / 回滚）

| 端点 | 说明 |
|------|------|
| `GET /genesis/evolution/snapshots` | 列出快照与 stable 指针 |
| `POST /genesis/evolution/rollback/{snapshot_id}` | 恢复文件 + 重注入路由 + 恢复 UI Schema |
| `POST /genesis/evolution/rollback-stable` | 回滚到最近一次成功部署 |

评测：`python scripts/run_evolution_benchmark.py`（需 API 已启动）

### P1 协议与 IDE 上下文

| 端点 / 文档 | 说明 |
|-------------|------|
| [`docs/PROTOCOL.md`](docs/PROTOCOL.md) | UI Schema 与事件约定 |
| `GET /genesis/factory/runs/{run_id}/diff` | 部署前后 module / UI diff |
| `ide_context` on evolve/run | 传入 `active_file`、编辑器摘要供 CEO/Coder |

IDE 右栏：指令台 + **LogStream**（轮询日志）+ **DiffView**（进化 diff）。

## 目录结构

```
├── app_sandbox/          # 文件沙箱（唯一可写数据区）
├── backend/              # FastAPI
├── scripts/              # Python 环境初始化
├── src/                  # Vue 前端
├── src-tauri/            # Tauri / Rust
│   ├── capabilities/     # genesis-main + 构建生成的 sandbox-fs
│   └── build.rs          # 生成沙箱 fs scope
└── requirements.txt
```

## 环境要求

- Node.js 18+
- Rust (stable) + MSVC 构建工具（Windows）
- Python 3.10+
