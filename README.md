<div align="center">

# Career Studio

**用项目材料核对简历，再围绕有依据的经历练习面试。**

![API · FastAPI](https://img.shields.io/badge/API-FastAPI-087F73?style=flat-square)
![Workflow · LangGraph](https://img.shields.io/badge/Workflow-LangGraph-455AB0?style=flat-square)
![Search · SQLite FTS5](https://img.shields.io/badge/Search-SQLite%20FTS5-24689B?style=flat-square)
![UI · React](https://img.shields.io/badge/UI-React-325B7C?style=flat-square)

**简体中文** · [English](README.en.md)　|　[动态演示](#动态演示) · [功能](#核心功能) · [示例](#核验示例) · [下载与安装](#下载与安装) · [首次使用](#首次使用) · [架构](#技术架构) · [FAQ](#常见问题)

</div>

## 动态演示

响应时间从 5 秒降到 1 秒，接口代码能证明吗？核对证据，标出缺少的压测记录，再练习面试追问。

[![观看 Career Studio 产品演示，时长 32 秒](docs/media/intro.webp)](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)

[观看演示 · 32 秒 · 1080p](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)　·　使用实际前端、示例数据和模拟接口。

## 产品定位

Career Studio 是一个面向个人本地使用的求职工作台：从简历中提取需要核对的表述，检索项目材料中的相关片段，帮助你发现证据和缺口，再用已审核经历练习文字面试。

它适合整理项目经历的学生和求职者，也适合在投递前检查简历说法、梳理岗位要求或演练面试追问。你始终需要判断材料是否真实、是否能说明自己的贡献，以及模型结论是否合理。

## 核心功能

| 模块 | 输入与操作 | 输出与边界 |
| --- | --- | --- |
| 任务工作台 | 新建或按编号切换任务，查看材料、待审核队列和阶段状态 | 刷新后恢复最近任务的概览，可在侧栏调整外观和模型设置 |
| 材料中心 | 导入简历、岗位描述、项目目录或粘贴文本 | 按名称或相对路径搜索、按类型筛选，每页预览 10 个入库片段；不执行导入的代码 |
| 表述提取 | 点击“提取能力主张”，按中文关键词和分句规则提取 | 本地完成，不调用模型。仅从简历提取，可能漏掉未命中规则的表述 |
| 证据检索与审核 | 对主张检索项目材料和补充说明，查看候选片段、理由和支持度 | 简历和岗位描述不作为能力证明；证据判定和人工接受或拒绝分开记录 |
| 审核报告 | 全部主张审核完成后在本地生成，包括被拒绝的主张 | 保留证据、风险、缺口和人工决定。可将当前显示版本导出为 Markdown。岗位对照仅作关键词初筛，不输出匹配率或录用概率 |
| 文字模拟面试 | 生成报告且至少接受一条主张后开始 | 默认 5 题，高级设置支持 1–10 题（含追问）。每次一题，先保存回答再生成下一题 |
| 复盘 | 结束面试后生成逐题复盘 | 对照原回答、建议和材料引用；可导出 Markdown，默认不附引用原文 |

## 核验示例

以下核验示例展示了一条说法如何从材料检查走向面试追问；[演示脚本](docs/demo-script.md)提供完整演示步骤。

> “将服务响应时间从 5 秒优化至 1 秒。”
>
> 这句话来自[虚构简历](examples/resume.md)。下面是对[示例接口代码](examples/projects/health-service/src/app.py)的人工解读，不是自动验证结果。

| 简历中的说法 | 现有代码能支持什么 | 还需要什么 |
| --- | --- | --- |
| 使用 FastAPI 提供健康检查接口 | 能找到 `GET /health` 和返回值 | 如声称独立负责，还要说明个人贡献 |
| 使用 Docker Compose 编排服务 | 接口代码没有说明部署方式 | Compose 文件或启动记录 |
| 响应时间从 5 秒降至 1 秒 | 接口代码没有测量结果 | 同一条件下的前后测试记录 |

可以追问：“那 5 秒是客户端等待的总时间，还是服务端处理请求的时间？” 实际问题会随材料和回答变化。即使接受某条表述，也不代表缺失的证据已经出现。

## 下载与安装

**当前以源码 + Docker 方式分发，不提供预打包安装程序。** 可在 [GitHub Releases](https://github.com/WingHoShi/job-evidence-agent-workbench/releases) 下载源码压缩包：

- [下载 v1.0.0 源码 ZIP](https://github.com/WingHoShi/job-evidence-agent-workbench/releases/download/v1.0.0/job-evidence-agent-workbench-v1.0.0.zip)，解压后进入目录；或
- 在终端克隆仓库：

```sh
git clone https://github.com/WingHoShi/job-evidence-agent-workbench.git
cd job-evidence-agent-workbench
```

本文对应当前仓库代码，固定版本的 ZIP 不会包含发布后的改动。需要 Docker Desktop，或 Docker Engine 与 Docker Compose，并使用 Linux 容器。Windows 启动脚本要求本机 Docker Desktop 和 Compose 2.24 或更新版本。首次构建需要网络。Windows 用户在项目根目录打开 PowerShell：

```powershell
& '.\Start Workbench.cmd' -Build -InitializeInterviews
```

首次需要初始化面试表。先阅读脚本提示的影响；输入 `INITIALIZE` 后，脚本才会停止本项目、备份业务数据库并添加面试表，成功后重新启动。已初始化时跳过。**初始化失败时保留报错和备份，不要删除数据或反复重试。** 日常使用可双击 `Start Workbench.cmd`；它不会自动构建或初始化。

启动后访问 <http://127.0.0.1:8001>，健康检查为 <http://127.0.0.1:8001/api/health>。健康检查只说明服务入口可用，不代表模型和面试流程已经验证。

<details>
<summary>macOS、Linux 或手动初始化</summary>

在项目根目录构建并启动，确认健康检查返回状态、业务数据库已建立：

```sh
docker compose up -d --build
docker compose ps
```

首次启用面试时，停止应用并运行迁移。迁移先检查并备份业务数据库，然后创建面试表。

```sh
docker compose stop app
docker compose run --rm --no-deps app python -m job_evidence_agent.migrate_interviews --database /app/data/workbench.sqlite3 --backup-dir /app/data/backups
```

**仅在迁移成功后**重新启动：

```sh
docker compose up -d --no-build app
```

失败时保持停止，保留报错和备份，先排查原因，不要删除数据库。日常无需重复初始化。更多说明见[部署指南](docs/deployment.md)。

</details>

## 首次使用

1. **下载**上面的 ZIP 并解压，或使用 `git clone`。
2. **启动** Docker 和工作台，首次初始化面试表。其他系统使用上方折叠步骤。
3. **打开页面** <http://127.0.0.1:8001>，确认工作台可访问。
4. **配置模型**：选择可信且兼容 OpenAI 聊天接口的服务，填写 Base URL（如 `https://api.example.com/v1`）、模型名和个人 API Key。工作台会追加 `/chat/completions`。测试连接与保存配置分别发起真实请求，**均可能计费**。
5. **创建任务并导入**[示例简历](examples/resume.md)、[示例岗位](examples/jd.md)和 [health-service 项目目录](examples/projects/health-service/)，分别选择对应材料类型。无需真实简历，也不用运行示例代码。
6. **提取并审核**简历表述，点击“开始逐条审核”，核对候选证据与缺口。接受未判定或有风险的主张需要再次确认，人工决定不会改变证据支持度。
7. **生成报告并开始面试**：全部主张审核完成后即可生成报告。**生成后锁定判定，无法撤销审核**。若全部拒绝，仍可查看报告，但不能开始面试。
8. **结束并复盘**：每题回答最多 2,000 字。末题答完后点击“结束面试并生成复盘”。提前结束会标记部分完成，零回答不调用复盘模型。报告和复盘均可本地导出 Markdown。

每个任务只保留首次成功提取的一批主张；简历修改后应新建任务。详细操作见[使用指南](docs/usage.md)。

## 技术架构

```mermaid
flowchart LR
    U[用户] --> UI[React + TypeScript]
    UI --> API[FastAPI]
    API --> A[LangGraph 证据审核]
    API --> I[LangGraph 文字面试]
    A --> R[SQLite FTS5: BM25 + RRF]
    R --> M[项目材料与补充说明]
    A --> G[证据门禁与人工决定]
    I --> S[面试会话与回答存储]
    A --> L[用户配置的模型服务]
    I --> L
    API --> D[SQLite 数据与工作流检查点]
```

- **检索与证据**：[retrieval.py](backend/src/job_evidence_agent/retrieval.py) 使用 SQLite FTS5 生成多组 BM25 排名，再用 RRF 融合。没有候选证据时不调用模型；充分支持需要项目材料，仅有补充说明最多为部分支持。
- **独立判定**：[gates.py](backend/src/job_evidence_agent/gates.py) 将确定性证据门禁与人工决定分开，接受有风险的表述不会抹去缺口。
- **工作流**：[audit.py](backend/src/job_evidence_agent/workflows/audit.py) 与 [interview.py](backend/src/job_evidence_agent/workflows/interview.py) 分别组织审核和面试。[interview_store.py](backend/src/job_evidence_agent/interview_store.py) 持久化面试状态，下一题生成失败时已提交回答仍保留。
- **岗位对照**：使用关键词规则辅助初筛，不是语义匹配模型，也不是招聘结论。

## 项目结构与文档

```text
backend/src/job_evidence_agent/  API、检索、审核和面试工作流
frontend/                       React 前端
examples/                       虚构简历、岗位和项目材料
docs/                           使用、部署和演示说明
compose.yaml                    本地容器配置
Start Workbench.cmd             Windows 启动入口
```

[使用指南](docs/usage.md) · [部署、备份与恢复](docs/deployment.md) · [演示脚本](docs/demo-script.md) · [反馈问题](https://github.com/WingHoShi/job-evidence-agent-workbench/issues)

## 隐私与使用范围

- 工作台面向本地单用户，无账号鉴权。**审核和面试会向配置的模型服务商发送相关材料、岗位内容和回答**。请只使用自己信任的接口，远程服务优先使用 HTTPS。导入前脱敏，勿将工作台暴露到公网。
- 保护 `data/` 和 `runtime-config/`；后者的 `model.env` 包含明文 API Key。数据库、日志和导出也可能包含个人信息。
- 报告包含证据摘录。复盘默认不附引用原文，勾选后附上已保存的引用片段。导出会遮盖部分常见密钥和 Windows 绝对路径，回答与来源路径仍可能包含隐私，分享前请检查。
- 工具不能认证代码作者、个人贡献或技术水平；不会自动拉取 GitHub、执行导入代码或代为投递。

## 常见问题

<details>
<summary>支持哪些文件？导入中断怎么办？</summary>

支持 UTF-8 文本（含 BOM）、Markdown、部分源码和配置文件、DOCX 正文段落与可复制文本 PDF，不提供 OCR。单次最多 200 个文件，每个不超过 2 MiB，单次入库正文合计不超过 10 MiB。文档解析超时或失败会跳过该文件。导入器过滤 `.env` 和部分依赖目录，不能识别所有秘密。中断后先刷新材料列表核对已保存内容，避免重复上传。详见[文件清单及限制](docs/usage.md#材料导入)。

</details>

<details>
<summary>修改简历或添加证据后，如何重新审核？</summary>

简历修改后新建任务并重新提取。生成报告前，补充材料后可“重新判定当前主张”。已审核的条目需先撤销审核才能重新判定。若只需核对旧结论，点击“查看已引用原文（不调用模型）”。刷新报告会重新计算岗位对照，下载 Markdown 仅导出当前显示版本。

</details>

<details>
<summary>面试中断、下一题失败或无法开始怎么办？</summary>

通过“切换任务”打开原任务，进入“模拟面试”查看历史。未提交草稿仅在当前浏览器会话中尽量保留。网络中断先“刷新状态”，此操作不调用模型。下一题生成失败时回答已保存，重试生成可能再次计费。每个任务只能有一轮未结束的新版面试。无法开始时检查面试表、报告和已接受主张。

</details>

<details>
<summary>如何备份与恢复？</summary>

停止应用后备份完整的 `data/` 与 `runtime-config/`，包括业务库和工作流检查点；若配置了自定义挂载目录，应先确认实际路径。恢复旧备份前另存当前数据，确认备份后新增记录可能丢失，并使用匹配的版本。迁移生成的业务库备份不能替代完整备份。详见[部署指南](docs/deployment.md)。

</details>

<details>
<summary>页面无法打开或模型配置失败怎么办？</summary>

确认 Docker 的 Linux 引擎已就绪、端口正确，并查看 `docker compose ps` 和 `docker compose logs --tail 100 app`。模型配置则检查 Base URL、模型名称、权限、额度和 API Key；连接测试和保存都可能产生费用。健康检查成功不等于模型可用。

</details>
