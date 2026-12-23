# 多 Agent 技术趋势研究报告生成器

输入一句研究主题，由技术研究员、趋势分析师、报告撰写者三个 Agent 顺序协作，异步生成一份 Markdown 技术趋势报告。

## 核心特性

- 三个角色分工：研究员搜集事实，分析师归纳趋势，撰写者组织报告
- 上游输出作为下游输入，分析师和撰写者不挂搜索工具
- 研究员调用 Tavily 获取外部资料；搜索失败或结果为空时，降级为模型自身知识，并把相关事实标为未核实
- FastAPI 提交任务后立即返回 `task_id`，报告生成由 Celery Worker 异步完成
- Docker Compose 可一键启动 API、Worker、MySQL 和 Redis

## 架构

```text
HTTP 请求（研究主题）
    -> FastAPI 写入 MySQL（pending）并投递 Celery
    -> Worker 按顺序执行三个 Agent
         研究员 -> Tavily 搜索
         分析师 -> 趋势判断
         撰写者 -> Markdown 报告
    -> 写入 MySQL，并保存到 output/
    -> 调用方按 task_id 查询结果
```

容器部署时，外部请求进入 API。API 和 Worker 都连接 MySQL 与 Redis。生产环境可用 Nginx 作为 80 端口入口。

## 技术栈

| 层次 | 选型 |
|---|---|
| 语言 | Python 3.11 |
| Web | FastAPI |
| 多 Agent 编排 | CrewAI |
| 模型 | DeepSeek，OpenAI 兼容接口 |
| 搜索 | Tavily |
| 异步任务 | Celery + Redis 7 |
| 数据库 | MySQL 8.0 |
| 迁移 | SQLAlchemy + Alembic |
| 操作台 | Streamlit 1.68 |
| 包管理 | uv |
| 容器 | Docker Compose |

## 快速开始

需要 Docker Desktop，或本机已安装 Python 3.11、MySQL 8 和 Redis 7。Redis 2.8 不能运行当前版本的 Celery。

```bash
cp .env.example .env
```

编辑 `.env`，至少替换这些项：

- `DEEPSEEK_API_KEY`
- `TAVILY_API_KEY`
- `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`
- `SECRET_KEY`

然后启动：

```bash
docker compose up -d --build
docker compose ps
curl http://localhost:8000/healthz
```

提交任务：

```bash
curl -X POST http://localhost:8000/api/v1/reports \
  -H "Content-Type: application/json" \
  -H "X-API-Key: key1" \
  -d "{\"topic\":\"低空经济产业技术趋势\"}"
```

用返回的 `task_id` 查询：

```bash
curl http://localhost:8000/api/v1/reports/<task_id> \
  -H "X-API-Key: key1"
```

报告生成大约需要 2 到 4 分钟。完成后，`output/` 里会有对应的 Markdown 文件。

如果 `.env` 里的 `API_KEYS` 留空，请求不用带 `X-API-Key`。

## Streamlit 操作台

除命令行外，仓库自带一个只走 HTTP 的浏览器操作台：它调用同一个 FastAPI，不负责生成，也不需要了解 CrewAI。

```powershell
.\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py
```

打开 `http://127.0.0.1:8501`：

- 侧边栏填 API 地址（默认 `http://127.0.0.1:8000`）和 `X-API-Key`；`.env` 里 `API_KEYS` 非空时会自动预填第一个 key。
- 「提交任务」有两个测试主题按钮，也可以自己填主题（1–500 字）；提交后 `task_id` 会写进地址栏，刷新页面也能接着看进度。
- 页面每 4 秒自动查询一次任务状态，`done` / `failed` 后自动停止；等待超过 15 分钟也会停，可以点「刷新一次」手动查询。
- 完成后显示 Markdown 报告和「下载 Markdown」按钮；任务失败时显示后端返回的 `error`。

启动前确保 `.env` 里已有 `API_KEYS`（页面会预填）或准备手动输入。若本机开了系统代理，命令行先设 `NO_PROXY=127.0.0.1,localhost`；页面内部的 HTTP 请求已显式绕开代理。

## 环境变量

| 变量 | 含义 | 是否必须替换 |
|---|---|---|
| `DEEPSEEK_API_KEY` | DeepSeek 密钥 | 是 |
| `DEEPSEEK_BASE_URL` | 模型接口地址，默认 `https://api.deepseek.com/v1` | 否 |
| `DEEPSEEK_MODEL` | 模型名，默认 `deepseek-chat` | 否 |
| `TAVILY_API_KEY` | Tavily 搜索密钥 | 是 |
| `API_KEYS` | 逗号分隔的接口密钥。留空则不校验 | 建议替换 |
| `SECRET_KEY` | 应用密钥 | 是 |
| `MYSQL_ROOT_PASSWORD` | MySQL root 密码 | 是 |
| `MYSQL_DATABASE` | 数据库名，默认 `report_db` | 否 |
| `MYSQL_USER` | 数据库用户，默认 `report_user` | 否 |
| `MYSQL_PASSWORD` | 数据库用户密码 | 是 |
| `REDIS_URL` | Redis 地址。容器内由 Compose 覆盖为 `redis` | 本机裸跑时改成 `127.0.0.1` |
| `CELERY_BROKER_URL` | Celery 队列，使用 Redis 1 号库 | 本机裸跑时改成 `127.0.0.1` |
| `CELERY_RESULT_BACKEND` | Celery 结果，使用 Redis 2 号库 | 本机裸跑时改成 `127.0.0.1` |

`.env` 不要提交。容器内的数据库和 Redis 主机名写在 `docker-compose.yml` 里，分别是 `mysql` 和 `redis`。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/healthz` | 健康检查，返回 `{"status":"ok"}` |
| POST | `/api/v1/reports` | 提交主题，返回 `task_id` |
| GET | `/api/v1/reports/{task_id}` | 查询 `pending`、`running`、`done` 或 `failed` |

`API_KEYS` 不为空时，后两个接口需要请求头 `X-API-Key`。

报告正文使用固定结构：

```text
# {主题} 技术趋势研究报告
## 一、研究背景
## 二、关键事实与技术要点
## 三、主要趋势判断
## 四、风险与不确定性
## 五、结论
```

## Linux 部署

```bash
curl -fsSL https://get.docker.com | sh
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
```

重新登录后：

```bash
git clone <仓库地址> multi-agent-report
cd multi-agent-report
cp .env.example .env
```

替换 `.env` 中的密钥和密码后启动：

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
curl http://<服务器公网IP>/healthz
```

生产覆盖文件会让 API 只监听本机，并由 Nginx 对外提供 80 端口。MySQL 和 Redis 只绑定 `127.0.0.1`。

## 遇到的问题与解决

- 本机 Redis 2.8 启动 Celery 5.7 时失败，报错为 `Write commands not allowed after non deterministic commands`。改用 Redis 7 后 Worker 可以启动。
- 容器内 CrewAI 需要可写的用户目录。运行用户没有家目录时，Worker 会因 `Permission denied: '/home/app'` 反复重启。镜像里已为 `app` 用户创建 `/home/app`。
- `uv export` 会读取 `pyproject.toml` 里的 README。构建阶段如果只复制依赖文件，镜像构建会失败。Dockerfile 已同时复制 `README.md`。
- Windows 检出的 `entrypoint.sh` 如果是 CRLF，容器无法执行。仓库用 `.gitattributes` 固定 shell 脚本为 LF，并在镜像构建时加上可执行权限。
- 本机开了系统代理时，访问 `127.0.0.1:8000` 可能被代理转发并返回 502。本地请求需要绕过代理。
- 国内网络直接访问 Docker Hub 或 PyPI 可能超时。构建前需要可用的镜像加速或代理。

## 已知局限

- 三个 Agent 按固定顺序执行，没有分支、循环或人工审批
- 没有持久化记忆，也没有接入向量库
- 没有报告质量评估
- Celery Worker 在单机运行，没有做分布式调度
- 搜索失败时会降级为模型知识，报告中的未核实内容需要人工复核

## 后续计划

- 用 LangGraph 重写同一流程，对比状态管理和调用成本
- 按需启用 Qdrant，做检索增强
- 接入链路追踪，观察每个 Agent 的调用过程
- 增加报告质量检查
