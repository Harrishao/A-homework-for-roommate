# 知识库 + Agent 调用能力 —— 技术栈与分阶段 MVP

> 本文档对应面试任务的两个部分：**(一) 一套可演示的知识库系统**（增删改查、上传、相关性/向量检索、流式返回）与 **(二) 把第一部分的检索能力封装成 agent 可调用的接口**。两部分是递进关系：一是底层能力，二是把能力暴露给 agent。本次方案选择"MCP server + skill 两者都做"，前端带 Web 界面，后端用 Python、前端用 Tauri + JS。

---

## 一、整体架构

```
┌──────────────────────────────────────────────────────────────┐
│                         用户 / Agent                            │
└──────────────┬───────────────────────────────┬────────────────┘
               │ (人用界面)                      │ (agent 调用)
               ▼                                ▼
        ┌─────────────┐                  ┌──────────────────┐
        │ Tauri 前端   │                  │  Skill (薄封装)   │
        │ React + SSE  │                  │  SKILL.md + 脚本  │
        └──────┬───────┘                  └────────┬─────────┘
               │ HTTP / SSE                         │ 调用
               ▼                                    ▼
        ┌──────────────────────────────────────────────────┐
        │             MCP Server (FastMCP)                  │
        │     tool: kb_search / kb_add / kb_list ...        │
        └──────────────────────┬───────────────────────────┘
                               │ 复用同一层
                               ▼
        ┌──────────────────────────────────────────────────┐
        │        Python 后端核心 (FastAPI)                   │
        │  文档管理 · 切分 · 向量化 · 检索 · 流式生成          │
        └──────────────────────┬───────────────────────────┘
                               ▼
        ┌──────────────────────────────────────────────────┐
        │   SQLite + sqlite-vec   ·   本地 Embedding 模型     │
        └──────────────────────────────────────────────────┘
```

设计要点：**检索核心只写一份**（Python service 层），FastAPI、MCP server、skill 三个入口都复用它，避免逻辑重复。这样"被 agent 调用"和"被人用界面调用"走的是同一套检索逻辑，演示效果一致。

---

## 二、技术栈

### 2.1 后端核心（Python）

| 模块 | 选型 | 说明 |
|------|------|------|
| Web 框架 | **FastAPI + Uvicorn** | 原生支持 async 与 SSE 流式响应（`StreamingResponse`），生态成熟 |
| 数据库 | **SQLite + sqlite-vec** | 单文件零运维，向量直接存在同一个 `.db` 里；几万条以内的知识片段检索足够快，适合本任务规模 |
| 向量化 | **bge-m3（本地）** | BAAI 出品，中文/多语种语义检索强，支持 dense+sparse，正好覆盖"搜'小孩子'命中《故乡》"这类语义检索考点；本地运行无需外部 API |
| 切分 | 自写 chunker | 按段落/句子切分长文（如《春》《故乡》），每段单独向量化入库 |
| 流式生成 | **SSE (text/event-stream)** | "返回的文字一个个出现"用 SSE 逐 token/逐句推送；若只回原文片段则直接逐句流出，若要 LLM 润色则接流式 LLM |
| ORM/迁移 | SQLAlchemy 或裸 SQL | 规模小，裸 SQL + 少量封装即可，带分页查询 |

> 备注：若后续数据量上万或需更强 RAG 能力，可平滑替换为 **Chroma / LanceDB**；service 层做了抽象，换向量库不影响上层。

### 2.2 封装层（两者都做）

| 入口 | 选型 | 说明 |
|------|------|------|
| MCP Server | **FastMCP（mcp Python SDK）** | 用 `@tool` 装饰器暴露 `kb_search` 等工具；schema 自动生成。这是"能被 agent 调用"的主力，通用性最强（Claude / Claude Code / 其他 MCP 客户端都能接） |
| Skill | **SKILL.md + 调用脚本** | 一个薄封装：skill 内部调用 MCP tool 或直接调后端 API，主要在 Claude 生态内使用，展示"封装成 skill"这条路也走通 |

两条路共用底层检索，工作量主要在 MCP server，skill 是其上的轻量壳。

### 2.3 前端（Web 界面，Tauri + JS）

| 模块 | 选型 | 说明 |
|------|------|------|
| 桌面壳 | **Tauri 2.x** | Rust + 系统 webview，体积小、可打包成 `.exe`/dmg；如果你希望第一部分有"可分发的桌面程序"形态，Tauri 正好满足 |
| UI 框架 | **React + Vite + TypeScript** | 生态成熟，流式渲染（逐字追加）实现简单 |
| 流式接收 | **EventSource / fetch ReadableStream** | 订阅后端 SSE，把逐句返回的文字增量渲染到界面，复刻 deepseek 那种打字机效果 |
| 样式 | Tailwind 或任意轻量方案 | 界面以可演示为先，不追求复杂设计 |

> **关于 Tauri 的权衡（建议）**：Tauri 的优点是能产出桌面 `.exe`，契合你最初"第一部分是不是要 exe"的设想；缺点是引入 Rust 工具链、打包配置更重，对一个演示型任务略偏重。**如果目标只是面试演示**，可以先用纯 Vite + React 跑浏览器版（开发最快），最后再用 Tauri 把同一套前端壳成桌面应用——前端代码几乎不用改。文档按 Tauri 方案写，但保留"先浏览器、后 Tauri 打包"作为降风险路径。

### 2.4 工程化
- 包管理：后端 `uv` 或 `pip + venv`；前端 `pnpm`
- 配置：`.env` 管理模型路径、DB 路径、端口
- 一键启动脚本：`make dev` / `npm run dev` 同时拉起后端与前端

---

## 三、分阶段 MVP

采用"先打通最小闭环，再逐层加考点"的顺序。每个阶段都可独立演示。

### M0 · 项目骨架
- 初始化后端 FastAPI 工程、前端 Vite 工程、统一目录与配置
- 跑通一个 `GET /health` 与前端空白页
- **产出**：能启动、能联调的空壳

### M1 · 知识库后端 CRUD + 分页→ 覆盖考点【一.1、一.2】
- SQLite 建表：`documents`（原文）、`chunks`（切片）
- 实现增/删/改/查 接口，查询带分页（`page` / `page_size`）
- 上传接口：支持上传 `.txt` 或直接 POST 文本
- **产出**：能用 curl/Postman 完成知识库的增删改查与上传
- **验收自测**：上传《春》《故乡》两篇 txt，能列表分页查看、能删改

### M2 · 向量化 + 相关性检索→ 覆盖考点【一.3】
- 接入 bge-m3，入库时对每个 chunk 生成向量存入 sqlite-vec
- 实现 `kb_search(query)`：对 query 向量化 → 向量近邻检索 → 返回 top-k 相关片段及所属文档
- **产出**：检索 API 跑通
- **验收自测**：搜"春天"命中《春》；搜"少年闰土"命中《故乡》；**语义搜"小孩子"也能命中《故乡》**（验证向量语义检索而非纯关键词）

### M3 · 流式返回→ 覆盖考点【一.4】
- 检索结果通过 SSE 逐句/逐 token 推送
- **产出**：`GET /kb/search/stream` 流式接口
- **验收自测**：命令行 curl 能看到文字一段段吐出

### M4 · Web 界面→ 覆盖考点【一 的可演示性】
- 前端三块：知识库管理（上传/列表/分页/删改）、搜索框、流式结果区
- 用 EventSource 接 SSE，实现打字机式逐字渲染
- 先浏览器版跑通，再用 Tauri 打包成桌面应用
- **产出**：可点可演示的界面 + 可选 `.exe`

### M5 · MCP Server→ 覆盖考点【二、二.1～4】
- 用 FastMCP 把 `kb_search`（以及 `kb_add`/`kb_list` 视情况）暴露为 MCP tool
- tool 输入 `query`，内部复用 M2 检索核心，返回相关结果
- 在 Claude Code / MCP 客户端里注册并实测调用
- **产出**：可被 agent 调用的 MCP server
- **验收自测**：agent 收到"帮我查一下春天相关内容" → 调用 tool → 返回《春》相关片段

### M6 · Skill 封装→ 覆盖考点【二.1 的另一条路】
- 写 `SKILL.md`，描述触发场景与参数，内部调用 MCP tool / 后端 API
- **产出**：一个 skill，展示 skill 路线同样可用

### M7 · 错误处理与打磨→ 覆盖考点【一/二 的健壮性】
- 统一错误处理：query 为空、知识库不存在/为空、检索无结果、向量模型加载失败、工具调用超时（设超时 + 友好降级）
- 返回结构标准化（成功/失败/错误码）
- 补 README、演示脚本、示例数据（《春》《故乡》）
- **产出**：可交付、可现场演示的完整项目

---

## 四、需求 → 阶段 对照表（自查用）

| 任务要求 | 落地阶段 |
|----------|----------|
| 一.1 知识库增删改查，带分页 | M1 |
| 一.2 支持上传 txt / 直接输入文本 | M1 |
| 一.3 相关性 / 向量语义查询 | M2 |
| 一.4 查询结果流式返回 | M3 / M4 |
| 二. 封装为 skill 或 mcp（本方案两者都做） | M5 + M6 |
| 二.1 输入 query | M2 / M5 |
| 二.2 查询知识库 | M2 / M5 |
| 二.3 返回相关结果 | M2 / M5 |
| 二.4 能被 agent 调用 | M5 / M6 |
| 二.5 基本错误处理（空 query / 库不存在 / 检索失败 / 超时） | M7 |

---

## 五、关键风险与对策

| 风险 | 对策 |
|------|------|
| bge-m3 本地加载慢/占内存 | 首次启动预热并缓存；资源紧张时降级为更小的 embedding 模型或 ONNX 量化版 |
| Tauri 工具链拖慢进度 | 先交付浏览器版，Tauri 打包放最后；前端代码不变 |
| 流式 + 检索的体验衔接 | 检索（快）先返回片段，再可选接流式 LLM 润色；两段式避免首字延迟 |
| MCP / skill 注册环境差异 | M5 完成即在真实 agent 客户端里实测调用，不留到最后 |

---

### 参考来源
- [MCP Python SDK (modelcontextprotocol/python-sdk)](https://github.com/modelcontextprotocol/python-sdk)
- [FastMCP 文档](https://gofastmcp.com/getting-started/welcome)
- [sqlite-vec 使用介绍](https://stephencollins.tech/posts/how-to-use-sqlite-vec-to-store-and-query-vector-embeddings)
- [SQLite vs Chroma 向量存储对比](https://stephencollins.tech/posts/sqlite-vs-chroma-comparative-analysis)
- [FlagEmbedding / BGE-M3](https://github.com/FlagOpen/FlagEmbedding)
- [2026 开源 Embedding 模型指南](https://www.bentoml.com/blog/a-guide-to-open-source-embedding-models)
