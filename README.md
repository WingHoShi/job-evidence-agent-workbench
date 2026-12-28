<div align="center">

# Career Studio

**用项目材料核对简历，再围绕有依据的经历练习面试。**

![API · FastAPI](https://img.shields.io/badge/API-FastAPI-087F73?style=flat-square)
![Workflow · LangGraph](https://img.shields.io/badge/Workflow-LangGraph-455AB0?style=flat-square)
![Search · SQLite FTS5](https://img.shields.io/badge/Search-SQLite%20FTS5-24689B?style=flat-square)
![UI · React](https://img.shields.io/badge/UI-React-325B7C?style=flat-square)

**简体中文** · [English](README.en.md)　|　[动态演示](#动态演示) · [核验示例](#核验示例) · [快速开始](#快速开始) · [技术设计](#技术设计) · [隐私与使用范围](#隐私与使用范围) · [常见问题](#常见问题)

</div>

## 动态演示

响应时间从 5 秒降到 1 秒，接口代码能证明吗？核对证据，标出缺少的压测记录，再练习面试追问。

[![观看 Career Studio 产品演示，时长 32 秒](docs/media/intro.webp)](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)

[观看演示 · 32 秒 · 1080p](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)　·　使用实际前端、示例数据和模拟接口。

## 核验示例

> “将服务响应时间从 5 秒优化至 1 秒。”
>
> 这句话出自仓库的[虚构简历](examples/resume.md)。如果你只有一份接口代码，能证明多少？

对照[示例服务](examples/projects/health-service/src/app.py)，可以把同一份简历里的说法拆开看。下表是对示例材料的人工解读。

| 简历中的说法 | 现有材料能支持什么 | 还需要什么 |
| --- | --- | --- |
| 使用 FastAPI 提供健康检查接口 | 能找到 `GET /health` 和返回值 | 如果声称独立负责，还要说明个人贡献 |
| 使用 Docker Compose 编排服务 | 接口代码没有说明部署方式 | Compose 文件或启动记录 |
| 响应时间从 5 秒降至 1 秒 | 接口代码里没有测量结果 | 同一条件下的前后测试记录 |

**可以怎样追问？** “那 5 秒是客户端等待的总时间，还是服务端处理请求的时间？” 这是示例问题，实际追问会随材料和回答变化。

## 快速开始

安装并启动 Docker，使用 Linux 容器和 Docker Compose。在仓库根目录打开 Windows PowerShell，执行以下命令。

```powershell
& '.\Start Workbench.cmd' -Build -InitializeInterviews
```

首次启动需要构建镜像并检查面试表。提示初始化时先阅读影响，输入 `INITIALIZE` 后才会停止本项目、备份数据库并添加面试表。成功后应用重新启动。已初始化的实例会跳过这一步。**若初始化失败，保留报错和备份，切勿删除数据或反复重试。**

<details>
<summary>macOS、Linux 或手动初始化</summary>

在项目根目录执行以下命令。

```powershell
docker compose up -d --build
docker compose ps
```

确认 <http://127.0.0.1:8001/api/health> 能显示状态信息，再进行初始化。

这一步用于启用模拟面试，只需在首次安装时完成。先停止应用，再运行初始化命令；命令会先检查并备份已有业务数据。

```powershell
docker compose stop app
docker compose run --rm --no-deps app python -m job_evidence_agent.migrate_interviews --database /app/data/workbench.sqlite3 --backup-dir /app/data/backups
```

**仅在命令成功后**继续启动应用。

```powershell
docker compose up -d --no-build app
```

如果初始化失败，保留报错和备份，先排查原因，不继续后续启动命令，也不要删除数据库。日常启动无需重复初始化。

</details>

1. 打开 <http://127.0.0.1:8001>，填写兼容 OpenAI 聊天接口的地址、模型名和个人 API Key。测试连接与保存配置分别发起请求，**均可能计费**。
2. 创建任务，分别导入[虚构简历](examples/resume.md)、[示例岗位](examples/jd.md)与 [health-service 目录](examples/projects/health-service/)。无需提供真实简历，也不用运行示例代码。
3. 提取简历表述，核对原文并逐条审核。生成报告且至少接受一条表述后，即可开始文字面试。
4. 默认每轮 5 题，每次展示一题。结束后对照原回答、追问与引用复盘。报告与复盘均可导出 Markdown。

日常使用双击 `Start Workbench.cmd`。其他平台的启动命令、备份和问题排查见[部署指南](docs/deployment.md)。

## 技术设计

前端使用 React 和 TypeScript，后端使用 FastAPI。LangGraph 分别组织[证据审核](backend/src/job_evidence_agent/workflows/audit.py)与[面试流程](backend/src/job_evidence_agent/workflows/interview.py)。

| 设计问题 | 实现 |
| --- | --- |
| 简历会不会被当成自身的证明？ | [检索模块](backend/src/job_evidence_agent/retrieval.py)只搜索项目材料和补充说明。SQLite FTS5 产生多组 BM25 排名，再用 RRF 融合。 |
| 人工接受了某条表述，证据不足的提醒还在吗？ | [证据判定](backend/src/job_evidence_agent/gates.py)和人工决定分开记录。报告保留材料缺口，岗位对照不输出录用概率。 |
| 模型生成下一题时失败怎么办？ | 先[保存已提交的回答](backend/src/job_evidence_agent/interview_store.py)，再请求下一题。重试生成时无需重复提交已保存的内容。 |

## 隐私与使用范围

- 面向个人本地使用，**审核和面试会把相关材料、岗位内容和回答发送给配置的模型服务商**。导入前先脱敏，勿将服务暴露到公网。
- 保护 `data/` 与 `runtime-config/`。后者的 `model.env` 包含明文密钥。导出复盘默认不附引用原文，回答和来源路径仍可能包含个人信息。
- 工具可以帮助核对项目事实，无法认证代码作者、个人贡献或技术水平。它不会自动拉取 GitHub、执行导入的代码或替你投递。

## 常见问题

<details>
<summary>支持哪些文件？导入中断怎么办？</summary>

支持 Markdown、TXT、DOCX、文本 PDF 和常见源码文本。单次最多 200 个文件，每个不超过 2 MB，入库文本合计不超过 10 MB。结果不确定时先刷新材料列表，核对已保存内容和跳过原因。

</details>

<details>
<summary>更新简历后如何重新审核？面试中断如何继续？</summary>

每个任务只保留首次成功提取的一批表述。简历有修改时另建任务。重新打开原任务可以查看已提交的回答与已保存的复盘，未提交的草稿可能丢失。无法开始面试时检查面试表、报告和人工接受记录。

</details>

[使用指南](docs/usage.md) · [演示脚本](docs/demo-script.md) · [部署与恢复](docs/deployment.md)
