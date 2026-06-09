# 找义开知识库

一个能装进 **Claude Code（或其他 agent）** 的本地知识库插件。

你把资料（txt 或直接粘文本）放进它，之后只要对 AI 说一句"帮我查一下春天相关内容"，
AI 就会自动从你的知识库里找出最相关的段落给你——支持**语义搜索**（搜"小孩子"也能搜到讲孩子的《故乡》，不只是关键词匹配）。

提供两种安装方式，**二选一即可**：
- **MCP 插件**（推荐）：通用性最强，Claude Code 等支持 MCP 的客户端都能用。
- **Skill**：在 Claude 生态内使用的另一条路。

---

## 第一步：准备（只需一次）

知识库的"大脑"是一个本地小程序，先把它装好并放进示例资料。

打开 PowerShell，进入项目里的 `backend` 文件夹，依次执行：

```powershell
cd backend
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements.txt

# 导入两篇示例资料《春》《故乡》（首次会自动下载一个语义模型，约 100MB，请耐心等）
.venv\Scripts\python.exe scripts\seed.py
```

看到下面这样的输出就说明准备好了：

```
搜 '春天' -> 《春》
搜 '少年闰土' -> 《故乡》
搜 '小孩子' -> 《故乡》
```

> 没有 `uv`？用 `pip` 也行：`python -m venv .venv` 后 `.venv\Scripts\python.exe -m pip install -r requirements.txt`。

---

## 方式一：作为 MCP 插件安装（推荐）

### 在 Claude Code 里注册

在**你的项目目录**下，把下面内容存成 `.mcp.json`（路径换成你机器上的真实路径，注意用双反斜杠）：

```json
{
  "mcpServers": {
    "knowledge-base": {
      "command": "C:\\...\\一个知识库调用skill\\backend\\.venv\\Scripts\\python.exe",
      "args": ["C:\\...\\一个知识库调用skill\\backend\\mcp_server.py"],
      "env": { "PYTHONIOENCODING": "utf-8" }
    }
  }
}
```

> 现成的模板在 `backend/mcp-config.example.json`，复制改路径即可。
> 也可以用命令行一键添加：
> `claude mcp add knowledge-base -- "C:\...\backend\.venv\Scripts\python.exe" "C:\...\backend\mcp_server.py"`

重启 Claude Code，看到 `knowledge-base` 已连接就成功了。

### 安装后怎么用

直接用大白话跟 AI 说，它会自动调用知识库：

```
你：帮我查一下春天相关内容
AI：（自动检索后）在《春》里找到这些相关内容：……

你：知识库里有讲小孩子的吗？
AI：（自动检索后）《故乡》里提到……
```

这个插件给 AI 提供了三个能力，AI 会按需自动选用：
| 能力 | 作用 |
|------|------|
| `kb_search` | 按你的问题语义检索，返回最相关的段落 |
| `kb_list` | 列出知识库里都有哪些文档 |
| `kb_add` | 把一段新内容存进知识库 |

---

## 方式二：作为 Skill 安装

Skill 方式需要后端服务在后台运行。先启动它（保持这个窗口开着）：

```powershell
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

然后把项目里的 `skill\kb-search` 整个文件夹**复制**到下面任一位置：
- 只在某个项目用：该项目的 `.claude\skills\` 下
- 所有项目都能用：`C:\Users\你的用户名\.claude\skills\` 下

重启 Claude Code 即可。之后同样用大白话提问，AI 识别到检索意图就会调用这个 skill。

---

## 管理你的知识库（可视化界面）

想方便地上传资料、查看/编辑/删除文档，可以打开网页版管理界面。

先确保后端在运行（见上方"方式二"的启动命令），再开一个新窗口启动界面：

```powershell
cd frontend
pnpm install
pnpm dev
```

浏览器打开 **http://localhost:4396** ，就能看到：
- **左边**：上传 txt / 直接输入文本、文档列表（翻页）、编辑、删除
- **右边**：搜索框 + 结果区，文字像打字机一样一个个蹦出来

在这里加的资料，AI 通过 MCP / skill 都能立刻搜到（用的是同一个知识库）。

---

## 常见问题

**Q：搜不到东西 / 提示知识库为空？**
先跑一遍准备步骤里的 `scripts\seed.py` 导入资料，或在网页界面里上传几篇。

**Q：skill 提示"无法连接后端"？**
skill 需要后端服务在运行，确认执行过 `uvicorn app.main:app --port 8000` 且窗口没关。
（MCP 方式不需要单独启动后端，Claude Code 会自己拉起。）

**Q：想用更强的检索效果，或接公司/厂商的向量模型？**
支持开启"重排"精排、或把向量模型换成服务商 API（OpenAI 兼容）。
改 `backend\.env` 即可，参数说明见 `backend\.env.example`。

**Q：能给别的 agent（不止 Claude）用吗？**
能。底层还提供了一个标准 HTTP 接口 `GET /api/search?q=...`，任何程序/agent 都能直接调用。

---

## 示例资料说明

`data\` 下的《春》《故乡》是为演示语义检索而**原创编写**的短文（非名著原文），
保留了"春天 / 少年闰土 / 小孩子"等关键词与语义，方便你直接体验效果。换成自己的资料即可正式使用。
