# Genesis Engine 蓝图

> **读者**：未来的你、Cursor Agent、协作者。  
> **目的**：把 `我的意图.md` 里散落的头脑风暴，提炼成可执行的工程文档。  
> **原始存档**：[`archive/我的意图_原始头脑风暴.md`](./archive/我的意图_原始头脑风暴.md)（1880 行对话原文，勿删）  
> **代码现状**：见仓库根目录 [`README.md`](../README.md)

---

## 0. 一句话

**Genesis（元始引擎）** = 本机桌面上的「自进化元软件引擎」：用户用大白话驱动多 Agent 在 `app_sandbox/` 里生成 FastAPI 模块 + UI Schema，热加载进当前进程，整窗由协议渲染；引擎自带 **Genesis IDE** 工作台，第一个「长出来」的应用是**自有智能编辑器**，而不是先做社交产品。

---

## 1. 北极星与边界

### 1.1 终极目标（愿景）

- 软件从「15MB 胚胎」起步，随用户话语长出骨骼（Python API）、皮肤（JSON UI）、记忆（SQLite 等，远期）。
- 打破「功能被程序员写死」：用户提供容器 + 养分（自然语言），软件形态由进化闭环决定。
- 长期：引擎可嵌入他方产品；大模型是大脑，引擎是身体（Mutator + Shadowbox + Canvas）。

### 1.2 当前战略（已拍板）

| 决策 | 内容 |
|------|------|
| **做引擎，不做社交产品（暂缓）** | 交友、房间、P2P 联机、造物社交等 → 远期，不在 P0–P2 |
| **技术栈** | Tauri 2 + Vue 3 + Tailwind + Embedded Python FastAPI |
| **数据区** | 仅 `app_sandbox/` 可写；Tauri `fs:scope` + Python 路径校验 |
| **第一个「长出来」的应用** | Genesis IDE（沙箱编辑 + 指令台接 CEO 流水线） |
| **整窗 UI** | Schema 驱动；工厂/设置收抽屉，非「上工厂下预览」 |

### 1.3 非目标（现阶段不做）

- 多租户 SaaS、K8s 编排、语义网关联邦、NPM SDK 对外发布  
- SWE-bench 级自动修全仓、改 `src/`/`backend/` 引擎本体（默认禁止，除非日后「开发者模式」）  
- 完整 Cursor 替代（LSP、Git 面板、Composer 全仓）— 属 P2+ 编辑器向能力  

---

## 2. 架构分层（实现对照）

```
┌─────────────────────────────────────────────────────────────┐
│  Tauri (Rust) — 窗口、拉起 Python、fs scope、进程监控(规划)   │
├─────────────────────────────────────────────────────────────┤
│  Vue 3 — SchemaRenderer + 语义组件 + App 壳层/抽屉          │
├─────────────────────────────────────────────────────────────┤
│  FastAPI — UI 协议、IDE API、Factory 流水线、router_manager │
├─────────────────────────────────────────────────────────────┤
│  app_sandbox/ — modules/*.py, evolved/*_UI_Schema.json,     │
│               .genesis/ (LLM 配置、Agent 模板)               │
└─────────────────────────────────────────────────────────────┘
```

### 2.1 三大元能力（愿景文档里的「极简内核」）

| 元能力 | 含义 | 代码落点 | 状态 |
|--------|------|----------|------|
| **骨骼** | 动态 API、热路由 | `backend/router_manager.py`, `app_sandbox/modules/` | ✅ 基础 |
| **皮肤** | UI Schema 协议渲染 | `src/components/SchemaRenderer.vue`, `schema/*` | ✅ 6 组件 |
| **大脑** | CEO→Coder→Tester→Deploy | `backend/factory/pipeline.py` | ✅ 基础 |

### 2.2 引擎三模块（远期命名，与代码映射）

| 愿景模块 | 设计意图 | 当前实现 |
|----------|----------|----------|
| **Mutator Core** | 原子化路由覆盖、热 pip | `router_manager` 注入；覆盖/卸载 **待做** |
| **Shadowbox Runtime** | Stable/Mutation 双指针、子进程隔离 | 文档有；**未实现** |
| **Universal Canvas** | 协议 SDK、高维组件 | 本仓库 Vue 组件集；**非独立 NPM** |

---

## 3. 五阶段开发（Cursor 提示词路线）

> 必须按顺序 Accept；原始提示词全文见 [`archive/我的意图_原始头脑风暴.md`](./archive/我的意图_原始头脑风暴.md) 末尾。

| 阶段 | 名称 | 交付物 | 状态 |
|------|------|--------|------|
| **一** | 地基与铁笼 | Tauri + Vue + FastAPI + `app_sandbox` fs scope | ✅ |
| **二** | 基因突变核 | `router_manager.py` 热注入 | ✅ |
| **三** | 万能画布 | `SchemaRenderer` + 4 基础语义组件 | ✅ |
| **四** | 赛博公司 | Agent Factory + LLM 配置 + deployer | ✅ |
| **五** | Genesis IDE | 文件树 + Monaco + 进化台 + 壳层 ide/product | ✅ 骨架 |

**阶段五之后**：优化**通用能力**（见第 6 节），而非加社交业务。

---

## 4. 通用能力六轴（优化引擎时只盯这些）

| 轴 | 定义 | 验收一句 |
|----|------|----------|
| **协议 UI** | JSON → 稳定渲染 + 事件回传 | 进化产物按钮能打到对应 API |
| **沙箱 IO** | 仅 `app_sandbox/` 读写 | 越界路径被拒绝 |
| **热进化** | 需求→Agent→测→挂路由+登记 UI | 同需求 5 次 ≥4 次可 deploy |
| **壳层** | IDE ↔ product 切换 | 进化后 IDE 不抢屏，可全屏预览产物 |
| **可观测** | 日志、失败可解释、可回滚 | 故意写坏能回到上一快照 |
| **编辑器向** | 自有 IDE 体验加深 | 上下文进 CEO、diff、试跑 API |

---

## 5. 轻量方案 vs 专业实验室

> 你不是「比实验室笨」，而是**优化目标不同**：个人可跑通的进化闭环 vs 可证明、可审计、可发论文。

### 5.1 对照总表

| 维度 | Genesis（轻量引擎） | 专业实验室 / 工业研究线 |
|------|---------------------|-------------------------|
| **隔离** | 目录沙箱 + 同进程 FastAPI | VM/容器、无网、资源配额 |
| **信任模型** | 生成代码与引擎同进程 | 不可信代码单独执行 |
| **正确性** | import/语法/路由探测 | 单测、E2E、benchmark、门禁 |
| **进化单位** | 文件 + 热路由 | 版本化 artifact + CI |
| **失败恢复** | 规划中（Git/快照） | 默认快照/回滚 |
| **可重复性** | 低（自然语言随机） | 固定任务集 + pass@k |
| **UI** | 6 组件 + normalizer 修 JSON | Schema 校验失败即 reject |
| **编辑器** | 沙箱 IDE + 指令台 | 全仓索引、LSP、多文件 patch |
| **分布式** | 单机 localhost | 语义网关、多租户 |

### 5.2 真差距（迟早要补）

1. **进化可信**：每次 deploy 快照 + 一键回滚 + **路由覆盖**（非只增不减）  
2. **评测**：`evolution_benchmark.yaml` 固定 3–5 条需求 + 自动判 pass  
3. **Tester 加深**：UI JSON Schema 校验 + smoke HTTP  
4. **执行隔离**：至少子进程跑 generated module  

### 5.3 故意轻量（不必学实验室全套）

- 不上 K8s、不做多租户、不先做语义网关  
- 不追 SWE-bench；产品是「元进化引擎 + 自有编辑器」  

### 5.4 你的优势（保留）

- Tauri + 协议 UI + 热部署 **端到端一体**  
- UI 与后端 **同一次进化** 交付  
- 改 `Coder_Agent.md` 即可迭代，迭代成本低  

---

## 6. 优化路线图（P0 → P3）

### P0 — 可信进化（最高 ROI）✅ 已落地（2026-05-23）

| # | 任务 | 落点 | 状态 |
|---|------|------|------|
| 1 | 进化快照 + 回滚 | `backend/evolution_snapshots.py`, `GET/POST /genesis/evolution/snapshots`, `rollback/{id}`, `rollback-stable` | ✅ |
| 2 | 同 `module_id` 覆盖部署时卸载旧路由 | `router_manager.unregister_module` + 注入前 `_unregister_bundle` | ✅ |
| 3 | Coder/Tester 契约 + Schema 校验 + smoke | `schema_validator.py`, `Coder_Agent.md`, `pipeline.py`, `code_tester.py` | ✅ |
| 4 | 评测集 | `app_sandbox/.genesis/evolution_benchmark.yaml`, `scripts/run_evolution_benchmark.py` | ✅ |

**验收**：同一需求进化 5 次，≥4 次可回滚、路由不脏、产物可点通 API。

**回滚用法**：

```http
GET  /genesis/evolution/snapshots
POST /genesis/evolution/rollback/{snapshot_id}
POST /genesis/evolution/rollback-stable
```

### P1 — 协议与壳层 ✅ 已落地（2026-05-23）

| # | 任务 | 落点 | 状态 |
|---|------|------|------|
| 4 | `LogStream`、`DiffView` | `src/components/schema/`, IDE 右栏栈 | ✅ |
| 5 | 事件与组件约定 | [`docs/PROTOCOL.md`](./PROTOCOL.md) | ✅ |
| 6 | IDE 进化上下文 | `ide/evolve`, `factory/run`, `pipeline._format_ide_context_block` | ✅ |
| 7 | 流水线 diff | `GET /genesis/factory/runs/{run_id}/diff`, `evolution_diff.py` | ✅ |

### P2 — 自有编辑器（仍属通用能力）

| # | 任务 |
|---|------|
| 7 | 多 tab、未保存标记、Monaco 与保存统一 |
| 8 | 沙箱元进化白名单（仅 `modules/`, `evolved/`, `.genesis/`） |
| 9 | 已注入路由列表 + 试调用面板 |

### P3 — 愿景终极项（有余力）

- `@engine.mutable_route` 原子替换  
- Shadow venv + 受限 pip  
- Tauri 看门狗 + Git 回滚  
- `genesis-engine-ui` NPM SDK  
- 语义网关 / 引擎对引擎  

---

## 7. 安全原则（工程落地）

| 层级 | 手段 | 状态 |
|------|------|------|
| 前端/控制 | Tauri capabilities → `app_sandbox/**` | ✅ |
| 执行 | 禁止 `eval`；动态代码 importlib + try/except | ✅ 部分 |
| 执行+ | OS 级子进程沙箱 / WASM | 📋 规划 |
| 网络 | 沙箱进程默认无 egress | 📋 规划 |
| 数据 | 源码、依赖、Agent `.md` 全在沙箱目录 | ✅ 倾向 |

**原则**：模型输出 = 不可信输入；进化先在 Mutation，晋升 Stable 要过 Tester 门禁（远期）。

---

## 8. 协议 UI 规范（摘要）

### 8.1 允许的组件类型

`SystemContainer` | `ActionButton` | `DataList` | `MonacoBox` | `FileTree` | `EvolutionConsole`

### 8.2 文档与代码

- 规范化：`backend/factory/schema_normalizer.py`  
- 渲染：`src/components/SchemaRenderer.vue`, `schema/SchemaNode.vue`  
- 事件：`POST /genesis/ui/event` + 部分直连 REST（IDE、shell 切换）

### 8.3 设计原则

- **不要让 Coder 直接改 Vue 源码**；只产出 UI Schema。  
- 非法 Schema：**拒绝或强校验** 优于静默修补（P1 目标）。  

---

## 9. Agent 流水线（摘要）

```
用户大白话
    → Cyber CEO（CEO_Agent.md）规划 / 招人
    → Coder（Coder_Agent.md）→ backend_logic.py + UI Schema
    → Tester（语法/import/路由）
    → HotDeployer → modules/ + evolved/ + store_product_schema
    → 前端轮询 schema version / 壳层切换
```

- LLM：OpenAI / DeepSeek / MOCK  
- 配置：`app_sandbox/.genesis/` 或 API `POST /genesis/factory/config`  
- IDE 触发：`POST /genesis/ide/evolve`  

---

## 10. 暂缓清单（产品向，勿占 P0）

- 造物社交、UI Schema 拓扑匹配、好友雷达、P2P/WebRTC 联机  
- 双层画布 + 外层固定社交壳  
- 游戏化/房间/克苏鲁组队等场景叙事  

**触发条件**：引擎 P0 验收通过后，再在 `product` 壳层用同一条流水线「长出」业务。

---

## 11. 关键路径速查（Agent 用）

| 用途 | 路径 |
|------|------|
| 沙箱 | `app_sandbox/` |
| 热模块 | `app_sandbox/modules/*.py` |
| UI 产物 | `app_sandbox/evolved/*_UI_Schema.json` |
| 路由 | `backend/router_manager.py` |
| 流水线 | `backend/factory/pipeline.py` |
| 壳层/IDE Schema | `backend/engine_shell.py` |
| 沙箱 FS | `backend/sandbox_fs.py` |
| 协议 | `backend/ui_protocol.py` |
| 前端渲染 | `src/components/SchemaRenderer.vue` |
| 入口 UI | `src/App.vue` |

---

## 12. 术语表

| 术语 | 含义 |
|------|------|
| **Genesis Core** | 本仓库桌面原型产品名 |
| **引擎 / 元始引擎** | 自进化能力集合，非单一 App |
| **壳层 shell** | `ide` 工作台 vs `product` 进化产物全屏 |
| **协议 UI** | UI Schema JSON 驱动 SchemaRenderer |
| **进化 / 热部署** | 写沙箱文件 + inject router + 登记 schema |
| **赛博 CEO** | 总控 Agent，协调 Coder/Tester |
| **Stable / Mutation** | 双指针：稳定版 vs 试验版（愿景，待实现） |

---

## 13. 文档维护

| 文件 | 用途 |
|------|------|
| **本文** | 结构化蓝图 + 路线图 + 实验室对照 |
| `archive/我的意图_原始头脑风暴.md` | 历史对话，只存档不改结构 |
| `我的意图.md` | 根目录入口索引 |
| `README.md` | 安装、启动、API 列表 |

**更新规则**：战略变更改第 1–2 节；实现完成改阶段表「状态」列；新痛点写入第 6 节 P0–P3。

---

*最后整理：2026-05-23 · 对应代码阶段五 IDE 骨架已落地*
