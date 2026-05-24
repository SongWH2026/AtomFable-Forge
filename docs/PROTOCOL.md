# Genesis UI Schema 协议

> 驱动 `SchemaRenderer` 的 JSON 契约。Coder Agent 必须遵守；`schema_validator` 在部署前校验。

## 文档结构

```json
{
  "version": "1.0.0",
  "title": "界面标题",
  "models": { "key": "value" },
  "root": { "id": "root", "type": "SystemContainer", "children": [] }
}
```

- 使用 `props`，**禁止** `properties` / `component` 别名。
- 必须有顶层 `root`。

## 允许的组件（8 种）

| type | 用途 |
|------|------|
| `SystemContainer` | 布局容器，`children` 递归 |
| `ActionButton` | 按钮，见下方事件规则 |
| `DataList` | 列表，`props.items` |
| `MonacoBox` | 代码编辑，**必须** `modelKey` |
| `FileTree` | 沙箱文件树（IDE） |
| `EvolutionConsole` | 进化指令台（IDE） |
| `LogStream` | 流水线日志轮询 |
| `DiffView` | 快照 diff 展示 |

## 事件与 API 两条路径

### 路径 A — UI 事件总线（推荐用于无独立 REST 的交互）

1. 组件触发 `schemaEvent`
2. `POST /genesis/ui/event` 携带 `SchemaEventPayload`
3. `ui_protocol.handle_ui_event` 更新 `models` 并返回消息

常见 `action`：

| action | 说明 |
|--------|------|
| `ide_save_file` | 保存 `ide_active_file` + `ide_editor_content` |
| `ide_refresh_tree` | 刷新 `ide_file_tree` |
| `engine_shell_ide` / `engine_shell_product` | 切换壳层 |
| `sync_evolution_script` | 同步脚本模型 |

### 路径 B — 直连 REST（带 `endpoint` 的绑定）

`EventBinding`：

```json
{
  "action": "calculate",
  "endpoint": "/evolved/my_module/add",
  "method": "GET",
  "payload": {}
}
```

流程：

1. 先走路径 A（记录事件）
2. `SchemaRenderer` 再按 `method` 调用 `endpoint`
3. `GET`：`apiClient.get(endpoint)`；`POST`：发送事件 payload

**ActionButton 硬性规则（P0/P1）**：

- 调用后端 API 的按钮 **必须** 含 `endpoint` + `method`
- `endpoint` 建议与 CEO 规划的 `api_prefix` 一致
- 禁止 4 个无差别「执行」按钮

## modelKey 约定（IDE）

| key | 含义 |
|-----|------|
| `ide_active_file` | 当前打开的沙箱相对路径 |
| `ide_editor_content` | Monaco 内容 |
| `ide_file_tree` | 文件树数据 |
| `ide_evolution_requirement` | 进化需求文案 |
| `ide_evolution_log` | 指令台 / LogStream 日志 |
| `ide_last_run_id` | 最近一次流水线 run_id |
| `ide_diff_summary` | Diff 摘要一行 |

## IDE 进化上下文（P1）

`POST /genesis/ide/evolve` 与 `POST /genesis/factory/run` 可带：

```json
{
  "ide_context": {
    "active_file": "modules/foo.py",
    "editor_content_preview": "...前 2500 字...",
    "shell_mode": "ide"
  }
}
```

CEO / Coder 提示词会优先在 `active_file` 上增量修改。

## Diff API

```
GET /genesis/factory/runs/{run_id}/diff
```

返回 `module_diff`、`ui_schema_diff`（unified diff 文本）。

## 壳层

- `GET/POST /genesis/engine/shell` — `mode`: `ide` | `product`
- 文档响应可含 `shellMode` 字段

## 参考实现

| 模块 | 路径 |
|------|------|
| 规范化 | `backend/factory/schema_normalizer.py` |
| 校验 | `backend/factory/schema_validator.py` |
| 事件 | `backend/ui_protocol.py` |
| 渲染 | `src/components/SchemaRenderer.vue` |
