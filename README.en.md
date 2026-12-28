<div align="center">

# Career Studio

**Check résumé claims against project files and practice answering follow-up questions.**

![API · FastAPI](https://img.shields.io/badge/API-FastAPI-087F73?style=flat-square)
![Workflow · LangGraph](https://img.shields.io/badge/Workflow-LangGraph-455AB0?style=flat-square)
![Search · SQLite FTS5](https://img.shields.io/badge/Search-SQLite%20FTS5-24689B?style=flat-square)
![UI · React](https://img.shields.io/badge/UI-React-325B7C?style=flat-square)

[简体中文](README.md) · **English**　|　[Walkthrough](#walkthrough) · [Example](#example) · [Quick start](#quick-start) · [Under the hood](#under-the-hood) · [Privacy](#privacy) · [FAQ](#faq)

</div>

## Walkthrough

Does the code prove that response time dropped from 5 seconds to 1? Inspect the endpoint, flag the missing benchmarks and practice answering an interview follow-up.

[![Watch the 32-second Career Studio demo](docs/media/intro.webp)](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22)

[Watch the demo · 32 s · 1080p](https://github.com/user-attachments/assets/bfcefc43-3750-4ba4-a547-52b1f7ad7f22) · Chinese UI and captions, sample data and simulated API responses.

## Example

> “Reduced service response time from 5 seconds to 1 second.”
>
> That line appears in the [fictional résumé](examples/resume.md). What can a reviewer verify from the code alone?

Here is a manual reading of the [sample service](examples/projects/health-service/src/app.py) alongside three claims in the résumé.

| Claim | What the code shows | What a reviewer still needs |
| --- | --- | --- |
| Built a FastAPI health check | The `GET /health` route and its response | Evidence of personal contribution if authorship matters |
| Deployed with Docker Compose | The route does not show deployment details | A Compose file or deployment log |
| Cut response time from 5 s to 1 s | No timing measurements appear in the route | Comparable before-and-after measurements |

**A possible follow-up** “Did the five seconds include the client's full wait, or only server processing time?” Actual questions depend on the materials and your answers.

## Quick start

Start Docker with Linux containers and Docker Compose. In Windows PowerShell, run this command from the repository root.

```powershell
& '.\Start Workbench.cmd' -Build -InitializeInterviews
```

The launcher builds the image and checks the interview tables. If initialization is needed, review the prompt. Entering `INITIALIZE` stops this app, backs up the database and adds the tables. The app restarts on success. Existing initialized instances skip this step. **On failure, keep the error output and backup. Do not delete data or repeatedly retry.**

<details>
<summary>macOS, Linux or manual initialization</summary>

Build the app and check its status.

```sh
docker compose up -d --build
docker compose ps
```

Wait for <http://127.0.0.1:8001/api/health> to respond and confirm the database exists. To initialize interview tables on first installation, stop the app and run the migration. It backs up the database before adding tables.

```sh
docker compose stop app
docker compose run --rm --no-deps app python -m job_evidence_agent.migrate_interviews --database /app/data/workbench.sqlite3 --backup-dir /app/data/backups
```

**Only after a successful migration**, start the app again.

```sh
docker compose up -d --no-build app
```

If the migration fails, leave the app stopped and keep the logs and backup for diagnosis.

</details>

1. Open <http://127.0.0.1:8001>. Enter an OpenAI-compatible chat endpoint, model name and personal API key. Testing the connection and saving settings each send a request. **Both may incur charges.**
2. Create a task and import the [fictional résumé](examples/resume.md), [job description](examples/jd.md) and [health-service folder](examples/projects/health-service/) under their respective categories. No personal résumé or code execution is required.
3. Extract the claims and inspect each supporting passage. Generate a report and accept at least one claim to unlock a text interview.
4. The default interview has five questions, shown one at a time. End the session to review your original answers, follow-ups and citations. Both reports and interview reviews export to Markdown.

For daily use on Windows, double-click `Start Workbench.cmd`. See [deployment and recovery](docs/deployment.md) for other platforms and backups.

## Under the hood

React and TypeScript provide the UI. The FastAPI backend uses LangGraph for separate [evidence review](backend/src/job_evidence_agent/workflows/audit.py) and [interview](backend/src/job_evidence_agent/workflows/interview.py) workflows.

| Question | Design choice |
| --- | --- |
| Can a résumé serve as its own evidence? | [Retrieval](backend/src/job_evidence_agent/retrieval.py) searches project materials and supplemental notes only. Reciprocal rank fusion combines several SQLite FTS5 BM25 rankings. |
| Does accepting a claim hide missing evidence? | [Evidence checks](backend/src/job_evidence_agent/gates.py) and human decisions stay separate. The report retains gaps and does not predict hiring odds. |
| What if the model fails while generating the next question? | The app [saves submitted answers](backend/src/job_evidence_agent/interview_store.py) before asking for the next question. Retry generation without resubmitting a saved answer. |

## Privacy

- This is a local, single-user app with a Chinese interface. **Reviews and interviews send relevant passages, job details and answers to your model provider.** Redact sensitive information before import and keep the service off the public internet.
- Protect `data/` and `runtime-config/`. The latter contains a plaintext key in `model.env`. Review exports omit quoted passages by default but may still contain personal details in answers or paths.
- Project files cannot establish authorship or skill. The app does not fetch GitHub repositories, execute imported code or submit job applications.

## FAQ

<details>
<summary>What files can I import? What if an import is interrupted?</summary>

Import Markdown, TXT, DOCX, text PDFs and common source files. The limits are 200 files per batch, 2 MB per file and 10 MB of extracted text in total. Refresh the materials list to check saved files and skipped items before retrying.

</details>

<details>
<summary>Can I update my résumé or resume an interview?</summary>

Each task keeps the first successful batch of extracted claims. Create a new task for an updated résumé. Reopen an existing task to see submitted answers and saved reviews. Unsubmitted drafts may be lost. To unlock an interview, check table initialization, report generation and accepted claims.

</details>

More guides in Chinese · [Usage](docs/usage.md) · [Demo script](docs/demo-script.md) · [Deployment and recovery](docs/deployment.md)
