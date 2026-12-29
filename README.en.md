<div align="center">

# Career Studio

**Check résumé claims against project materials, then practice interviews around reviewed experience.**

![API · FastAPI](https://img.shields.io/badge/API-FastAPI-087F73?style=flat-square)
![Workflow · LangGraph](https://img.shields.io/badge/Workflow-LangGraph-455AB0?style=flat-square)
![Search · SQLite FTS5](https://img.shields.io/badge/Search-SQLite%20FTS5-24689B?style=flat-square)
![UI · React](https://img.shields.io/badge/UI-React-325B7C?style=flat-square)

[简体中文](README.md) · **English**　|　[Walkthrough](#walkthrough) · [Features](#features) · [Example](#verification-example) · [Download and install](#download-and-install) · [First use](#first-use) · [Architecture](#architecture) · [FAQ](#faq)

</div>

## Walkthrough

Does the code prove that response time dropped from 5 seconds to 1? Inspect the endpoint, flag the missing benchmarks and practice answering an interview follow-up.

[![Watch the 32-second Career Studio demo](docs/media/intro.webp)](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)

[Watch the demo · 32 s · 1080p](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22) · Chinese UI and captions, sample data and simulated API responses.

## What is Career Studio?

Career Studio is a local, personal job-search workbench. It extracts claims from a résumé, retrieves relevant passages from project materials to help identify evidence and gaps, and lets you practice text interviews based on reviewed experience.

It is intended for students and job seekers preparing project descriptions, checking résumé claims before applying, reviewing job requirements, or practicing follow-up questions. You remain responsible for judging whether the materials are accurate, demonstrate your contribution, and support the model conclusions. The interface is in Chinese.

## Features

| Module | Input and action | Output and boundaries |
| --- | --- | --- |
| Task workbench | Create a task or switch by ID and inspect materials, the review queue and stages | Reloading restores the last task overview. The sidebar offers appearance and model settings |
| Materials | Import a résumé, job description, project directory or pasted text | Search by name or relative path, filter by type and preview 10 stored passages at a time. Imported code is never executed |
| Claim extraction | Select “提取能力主张” to extract claims using Chinese keywords and sentence boundaries | Runs locally on the résumé alone, without a model call. Statements outside the rules may be missed |
| Evidence and review | Retrieve project materials and supplemental notes for a claim; inspect passages, rationale and support | The résumé and job description are not evidence of ability; evidence decisions and human acceptance or rejection are recorded separately |
| Audit report | Generate locally after reviewing every claim, including rejected claims | Retains evidence, risks, gaps and human decisions. Export the displayed version as Markdown. Keyword screening gives no match rate or hiring probability |
| Text interview | Start after generating a report and accepting at least one claim | Five questions by default, or 1–10 including follow-ups in advanced settings. Each answer is saved before the next question is generated |
| Review | Generate a question-by-question review after ending the interview | Compare original answers, suggestions and citations; export Markdown without quoted passages by default |

## Verification example

The example below illustrates a path from checking a claim to an interview follow-up; the [demo script](docs/demo-script.md) describes a full walkthrough.

> “Reduced service response time from 5 seconds to 1 second.”
>
> This claim comes from the [fictional résumé](examples/resume.md). The table is a manual reading of the [sample endpoint](examples/projects/health-service/src/app.py), not an automated verification result.

| Claim | What the code shows | What is still needed |
| --- | --- | --- |
| Built a FastAPI health check | The `GET /health` route and response | An account of personal contribution if claiming sole responsibility |
| Deployed with Docker Compose | The endpoint does not describe deployment | A Compose file or deployment record |
| Cut response time from 5 s to 1 s | The endpoint contains no measurements | Comparable before-and-after measurements |

A possible follow-up: “Did the five seconds include the full client wait, or only server processing time?” Actual questions depend on the materials and answers. Accepting a claim does not supply missing evidence.

## Download and install

**The current distribution is source code + Docker; there is no packaged installer.** Download a source archive from [GitHub Releases](https://github.com/WingHoShi/job-evidence-agent-workbench/releases):

- [Download the v1.0.0 source ZIP](https://github.com/WingHoShi/job-evidence-agent-workbench/releases/download/v1.0.0/job-evidence-agent-workbench-v1.0.0.zip) and extract it; or
- Clone the repository in a terminal:

```sh
git clone https://github.com/WingHoShi/job-evidence-agent-workbench.git
cd job-evidence-agent-workbench
```

This guide describes the current repository. A versioned ZIP excludes later changes. You need Docker Desktop, or Docker Engine with Docker Compose, using Linux containers. The Windows launcher requires local Docker Desktop and Compose 2.24 or newer. The first build requires network access. On Windows, open PowerShell in the project root:

```powershell
& '.\Start Workbench.cmd' -Build -InitializeInterviews
```

Interview tables need initialization on first use. Read the prompt first; only after you enter `INITIALIZE` will the launcher stop this project, back up the business database and add the tables. It restarts the app on success and skips initialization when already complete. **If initialization fails, keep the error output and backup; do not delete data or repeatedly retry.** For daily use, double-click `Start Workbench.cmd`; it does not automatically build or initialize.

Open <http://127.0.0.1:8001> after startup. The health endpoint is <http://127.0.0.1:8001/api/health>. A healthy endpoint confirms the service is reachable, not that the model or interview workflow has been verified.

<details>
<summary>macOS, Linux, or manual initialization</summary>

Build and start from the project root, then confirm the health endpoint responds and the business database exists:

```sh
docker compose up -d --build
docker compose ps
```

To enable interviews for the first time, stop the app and run the migration. It checks and backs up the business database before creating the interview tables.

```sh
docker compose stop app
docker compose run --rm --no-deps app python -m job_evidence_agent.migrate_interviews --database /app/data/workbench.sqlite3 --backup-dir /app/data/backups
```

Restart **only after the migration succeeds**:

```sh
docker compose up -d --no-build app
```

On failure, leave the app stopped, keep the error output and backup, and investigate before proceeding. Do not delete the database. Daily startup does not require another migration. See the [deployment guide](docs/deployment.md).

</details>

## First use

1. **Download** and extract the ZIP above, or use `git clone`.
2. **Start** Docker and the workbench, initializing the interview tables on first use. Other platforms can follow the expandable instructions above.
3. **Open** <http://127.0.0.1:8001> and check that the workbench is reachable.
4. **Configure a model** with a trusted OpenAI-compatible base URL such as `https://api.example.com/v1`, model name and personal API key. The workbench appends `/chat/completions`. Testing the connection and saving settings make separate real requests. **Both may incur charges.**
5. **Create a task and import** the [sample résumé](examples/resume.md), [sample job description](examples/jd.md) and [health-service project directory](examples/projects/health-service/) under their respective material types. No real résumé or execution of sample code is needed.
6. **Extract and review** résumé claims. Select “开始逐条审核” and check the original text, candidate evidence and gaps. Accepting an unassessed or risky claim requires confirmation. Human decisions leave evidence support unchanged.
7. **Generate a report and start an interview** after reviewing every claim. **Generating the report locks assessments and prevents undoing decisions.** If you rejected all claims, you can still generate a report, but you cannot start an interview.
8. **End and review** the session. Answers are limited to 2,000 characters each. After the last answer, select “结束面试并生成复盘”. Ending early marks the session as partial. With zero answers there is no review model call. Both reports and reviews can be exported locally as Markdown.

Each task retains its first successfully extracted batch of claims. Create a new task after changing the résumé. See the [usage guide](docs/usage.md) for details.

## Architecture

```mermaid
flowchart LR
    U[User] --> UI[React + TypeScript]
    UI --> API[FastAPI]
    API --> A[LangGraph evidence review]
    API --> I[LangGraph text interview]
    A --> R[SQLite FTS5: BM25 + RRF]
    R --> M[Project materials and notes]
    A --> G[Evidence gates and human decisions]
    I --> S[Interview sessions and answers]
    A --> L[User-configured model provider]
    I --> L
    API --> D[SQLite data and workflow checkpoints]
```

- **Retrieval and evidence:** [retrieval.py](backend/src/job_evidence_agent/retrieval.py) produces multiple SQLite FTS5 BM25 rankings and combines them with RRF. No candidate evidence means no model call. Full support requires project material; supplemental notes alone can provide at most partial support.
- **Separate decisions:** [gates.py](backend/src/job_evidence_agent/gates.py) separates deterministic evidence gates from human decisions. Accepting a risky claim does not erase its gaps.
- **Workflows:** [audit.py](backend/src/job_evidence_agent/workflows/audit.py) and [interview.py](backend/src/job_evidence_agent/workflows/interview.py) organize review and interviews respectively. [interview_store.py](backend/src/job_evidence_agent/interview_store.py) persists interview state, keeping submitted answers if generating the next question fails.
- **Job comparison:** Keyword rules provide a preliminary screen, not a semantic matching model or a hiring decision.

## Project structure and documentation

```text
backend/src/job_evidence_agent/  API, retrieval, review and interview workflows
frontend/                       React frontend
examples/                       Fictional résumé, job description and project materials
docs/                           Usage, deployment and demo documentation
compose.yaml                    Local container configuration
Start Workbench.cmd             Windows launcher
```

[Usage guide](docs/usage.md) · [Deployment, backup and recovery](docs/deployment.md) · [Demo script](docs/demo-script.md) · [Report an issue](https://github.com/WingHoShi/job-evidence-agent-workbench/issues) (guides are in Chinese)

## Privacy and scope

- The workbench is for local, single-user use and has no account authentication. **Reviews and interviews send relevant materials, job details and answers to the configured model provider.** Choose a trusted endpoint and prefer HTTPS for remote services. Redact sensitive information before import and keep the workbench off the public internet.
- Protect `data/` and `runtime-config/`; the latter contains a plaintext API key in `model.env`. Databases, logs and exports may also contain personal information.
- Reports include evidence excerpts. Interview reviews omit quoted passages by default. Opting in adds saved excerpts for cited sources. Exports mask some common credentials and absolute Windows paths. Check answers and source paths before sharing.
- The tool cannot certify authorship, individual contribution or technical ability. It does not fetch GitHub repositories, execute imported code or submit applications.

## FAQ

<details>
<summary>What files are supported, and what if import is interrupted?</summary>

Import UTF-8 text (with or without a BOM), Markdown, selected source and configuration files, DOCX body paragraphs and text-based PDFs. There is no OCR. Each batch allows up to 200 files, 2 MiB per file and 10 MiB of stored body text. Documents that time out or fail to parse are skipped. The importer filters `.env` and some dependency directories but cannot identify every secret. After interruption, refresh the materials list and check saved items before retrying. See the [format list and limits](docs/usage.md#材料导入).

</details>

<details>
<summary>How do I review an updated résumé or new evidence?</summary>

Create a new task after changing the résumé. Before generating the report you can add evidence and reassess the current pending claim. Undo a completed review first to reassess it. To inspect saved citations without a model call, select “查看已引用原文（不调用模型）”. Refreshing a report recalculates job coverage. Downloading Markdown exports the displayed version only.

</details>

<details>
<summary>What if an interview is interrupted, the next question fails, or I cannot start?</summary>

Use “切换任务” to reopen the task, then “模拟面试” to view history. Draft recovery is best effort within the current browser session. After a network interruption, use “刷新状态” first. This makes no model call. If the next question fails, the answer is already saved and retrying generation may incur another charge. Each task allows one unfinished new-format session. Check interview table initialization, report generation and acceptance of at least one claim.

</details>

<details>
<summary>How do I back up and restore data?</summary>

Stop the app and back up the complete `data/` and `runtime-config/` directories, including the business database and workflow checkpoints. If custom mounts are configured, first verify their actual paths. Before restoring an older backup, save the current data separately and account for records created since the backup; use a matching version. The migration business database backup does not replace a complete backup. See the [deployment guide](docs/deployment.md).

</details>

<details>
<summary>What if the page or model configuration does not work?</summary>

Check that the Docker Linux engine is ready and the port is correct, then inspect `docker compose ps` and `docker compose logs --tail 100 app`. For model configuration, check the base URL, model name, permissions, quota and API key; both connection tests and saving may incur charges. A healthy endpoint does not establish model availability.

</details>
