<div align="center">

# Enterprise Agentic AI Assistant

**A research workspace for connected enterprise knowledge.**

Investigate projects across Gmail, Notion and Jira, retrieve cited evidence,<br>
remember important context and follow every step of the agent's execution.

`Python 3.10+` · `Flask` · `MCP` · `SQLite` · `LangSmith`

[Quick start](#quick-start) · [Features](#features) · [Architecture](#architecture) · [Configuration](#configuration) · [Evaluation](#evaluation)

</div>

---

## Overview

Ask a question about a project and the assistant creates a search plan, retrieves relevant information from connected tools, screens the results and returns an evidence-backed answer with source citations.

> **Try it without credentials.** Demo mode includes fictional Project X records from Gmail, Notion and Jira, so you can explore the entire research workflow locally.

## Features

| 🔎 Research & retrieval | 🧠 Persistent memory |
| :--- | :--- |
| Break complex questions into multiple searches, retrieve evidence concurrently through MCP and rank relevant results. | Save important facts and recent conversation context across requests using SQLite. |
| **🛡️ Guardrails & approvals** | **📚 Source citations** |
| Screen prompts and retrieved documents for injection, redact sensitive content and request approval for supported Jira write actions. | Inspect evidence excerpts, source links and validated citation identifiers alongside each answer. |
| **📊 Execution metrics** | **🔭 Observability** |
| Review latency, token usage, evidence counts, statuses and connector failures in the dashboard. | Follow the execution trace in the workspace and optionally inspect nested spans in LangSmith. |

## Workspace

| Assistant | Memory | Evaluation metrics |
| :--- | :--- | :--- |
| Ask questions, inspect citations and follow the execution trace. | Review context saved for your browser session. | Explore recent agent performance and reliability metrics. |

## Quick start

**Requirements** — Python 3.10 or later.

**1. Set up the environment**

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Start the assistant**

```sh
cp .env.example .env
python run.py
```

**3. Open the workspace**

[**Launch at http://127.0.0.1:8000 →**](http://127.0.0.1:8000)

The default demo mode runs with deterministic planning and cited evidence excerpts. An LLM API key is optional.

### Try these prompts

| Prompt | Explore |
| :--- | :--- |
| `Summarize Project X this quarter and identify major risks` | Multi-step research and citations |
| `What deadlines changed for Project X?` | Cross-source investigation |
| `Remember that Project X is our highest priority` | Persistent memory |
| `create Jira issue in PX: Review risks` | Approval workflow |

For the Jira action, approve or cancel the prepared issue in the UI. Demo approvals simulate issue creation. Live creation requires configured Jira credentials and `JIRA_ENABLE_WRITES=true`.

## Architecture

```mermaid
flowchart TD
    U[Browser workspace] --> F[Flask API]
    F --> G[Input guardrails]
    G --> P[Query planner]
    G --> A[Approval gate]
    A --> J[Jira write action]
    M[(SQLite memory)] <--> P
    P --> MCP[MCP client]
    MCP --> S[Local stdio MCP server]
    S --> GM[Gmail]
    S --> N[Notion]
    S --> JR[Jira]
    GM --> E[Screen and rank evidence]
    N --> E
    JR --> E
    E --> L[Answer synthesis]
    L --> C[Citation validation]
    C --> R[Response and execution trace]
    R --> U
    R --> M
    R -.-> LS[Optional LangSmith tracing]
```

The bundled MCP client initializes the local stdio server, discovers tools and invokes its read-only search tool concurrently for the planned queries. The assistant screens and ranks retrieved evidence before generating an answer.

When an OpenAI-compatible LLM is configured, it can assist with planning and synthesis. The local fallback uses deterministic planning and extracts cited source excerpts. Responses and execution metrics are persisted in SQLite alongside explicitly remembered facts and recent conversation context.

## Configuration

### Data sources

Set `DATA_MODE=live` in `.env` and configure the credentials for the sources you want to use.

| Source | Environment variables | Retrieval scope |
| :--- | :--- | :--- |
| Gmail | `GMAIL_ACCESS_TOKEN` | Message snippets using a read-only Google OAuth access token |
| Notion | `NOTION_TOKEN` | Title search and top-level blocks from pages shared with the integration |
| Jira | `JIRA_BASE_URL`<br>`JIRA_EMAIL`<br>`JIRA_API_TOKEN` | Issue search using an Atlassian account with read access |

### Optional LLM

```dotenv
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1
```

The model endpoint must support OpenAI-compatible chat completions with JSON responses. See [`.env.example`](.env.example) for the starter configuration.

### LangSmith tracing

Create an API key in [LangSmith](https://smith.langchain.com/) and add these values to `.env` after installing the project dependencies.

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your-key
LANGSMITH_PROJECT=enterprise-agentic-ai
LANGSMITH_TRACE_DEMO_CONTENT=false
```

If your workspace uses agent environments, create the agent and configure `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` as appropriate for your workspace, or use the environment's tracing project name.

Restart the app and submit a demo question. The root run contains child spans for input screening, memory, planning, each MCP search, retrieval screening, synthesis and citation validation. The dashboard reports whether tracing is configured.

Live-mode traces contain operational metadata, including timings, counts, source names, statuses and metrics. Raw prompts, source text, memory and answers are excluded. For demo experiments only, set `LANGSMITH_TRACE_DEMO_CONTENT=true` to opt into redacted query and answer content.

## Evaluation

Run the test suite locally.

```sh
python -m unittest discover -s tests -v
```

The [GitHub Actions workflow](.github/workflows/evaluation.yml) runs the same checks on pushes and pull requests.

| Evaluation area | Coverage |
| :--- | :--- |
| Retrieval | Evidence retrieval, citations and missing evidence |
| Guardrails | Prompt and document injection, risky requests and input validation |
| Memory | Browser-session isolation |
| Reliability | Tool failure handling and trace metrics |

## Security and deployment

This is a local, single-user prototype. Before deploying it to the Internet, add verified identity and per-user source authorization, encrypted credential storage, OAuth refresh flows, rate limits and production serving configuration.

The built-in citation check verifies identifiers and coverage. Semantic entailment evaluation, advanced injection detection and additional trace analysis are future extensions.

Never commit `.env` or the `data/` directory.

---

<div align="center">

**Enterprise Agentic AI Assistant** · [Back to top ↑](#enterprise-agentic-ai-assistant)

</div>
