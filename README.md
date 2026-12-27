# Multi-Agent Software Development Workflow using CrewAI

This project is a team of 8 AI agents, built with [CrewAI](https://crewai.com), that turns a written requirement into an architecture, Python code, tests and reviews. Run it from a web studio called AgentForge or from the command line. The agents use a language model on Groq, and each run can be logged to Supabase.

## Features

- 8 agents with fixed roles, from requirements to the final report
- Web studio that shows each agent's progress live
- Command-line run from a Markdown requirements file
- Up to 10 Groq API keys, with a switch to the next key when one hits its rate limit
- Every agent's result saved as a Markdown file in `outputs/`
- Optional run logs in Supabase
- Guest access, so you can open the studio without an account

## Architecture

```
                    REQUIREMENTS (User Prompt)
                          │
                          ▼
                ┌───────────────────┐
                │ Agent 1           │
                │ Requirement       │
                │ Extractor         │
                └─────────┬─────────┘
                          │ (Features Spec)
                          ▼
                ┌───────────────────┐
                │ Agent 2           │
                │ System Architect  │
                └─────────┬─────────┘
                          │ (Architecture & APIs)
                          ▼
                ┌───────────────────┐
                │ Agent 3           │
                │ Developer         │
                └─────────┬─────────┘
                          │ (Python Code)
                          ▼
                ┌───────────────────┐
                │ Agent 4           │
                │ QA Tester         │
                └─────────┬─────────┘
                          │ (QA Test Suite & Bugs)
             ┌────────────┼────────────┐
             ▼            ▼            ▼
        Security      Performance   Maintainability
        Agent 5        Agent 6        Agent 7
        (OWASP/Auth)   (N+1/Latency)  (SOLID/Clean)
             │            │            │
             └────────────┼────────────┘
                          ▼ (All Audits Combined)
                ┌───────────────────┐
                │ Agent 8           │
                │ Test Coverage     │
                │ & Gap Analysis    │
                └─────────┬─────────┘
                          │
                          ▼
                    FINAL REPORT
```

## The 8 agents

| No. | Role | What it writes | Sample output |
|---|---|---|---|
| 1 | Requirement Extractor | Features, user roles, data entities and acceptance criteria | [features.md](outputs/features.md) |
| 2 | System Architect | Tech stack, ASCII diagram, database schema and REST endpoints | [architecture.md](outputs/architecture.md) |
| 3 | Developer | Python code with FastAPI, SQLAlchemy, Pydantic and JWT login | [implementation.md](outputs/implementation.md) |
| 4 | QA Tester | pytest unit and integration tests, edge cases and a ranked bug report | [qa_report.md](outputs/qa_report.md) |
| 5 | Security Reviewer | OWASP Top 10 review with CWE numbers and safer code | [security_review.md](outputs/security_review.md) |
| 6 | Performance Reviewer | N+1 queries, slow algorithms and missing indexes | [performance_review.md](outputs/performance_review.md) |
| 7 | Maintainability Reviewer | SOLID and DRY problems, with refactored code | [maintainability_review.md](outputs/maintainability_review.md) |
| 8 | Test Coverage Reviewer | Coverage gap table and a testing checklist from all the earlier work | [test_coverage_review.md](outputs/test_coverage_review.md) |

The sample outputs come from a run on the task management API described in [inputs/requirements.md](inputs/requirements.md).

## Quick start

You need Python 3.11 to 3.13 and a Groq API key.

```bash
git clone https://github.com/massna-ijaz/Multi-Agent-Software-Development-Workflow-using-CrewAI.git
cd Multi-Agent-Software-Development-Workflow-using-CrewAI

python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux or Mac

pip install -r requirements.txt
cp .env.example .env         # then add your Groq key to .env
```

Start the web studio and open http://localhost:8000:

```bash
python server.py
```

Or run the agents from the command line:

```bash
python main.py                                  # uses inputs/requirements.md
python main.py --requirements path/to/file.md   # uses your own file
python main.py --demo                           # short test with a to-do API
```

## Project structure

```
.
├── main.py                 Command-line runner
├── server.py               Web studio and live progress stream
├── supabase_setup.sql      SQL schema for the run logs
├── config/
│   ├── agents.yaml         Agent definitions
│   └── tasks.yaml          Task definitions
├── src/
│   ├── crew.py             Crew assembly
│   ├── key_rotator.py      Groq key rotation
│   ├── pipeline_engine.py  Step-by-step pipeline for the studio
│   ├── gm_engine.py        Orchestrator for the studio chat
│   ├── agents/             The agent factory functions
│   ├── tasks/              Task definitions
│   └── tools/              File tools
├── inputs/
│   └── requirements.md     Sample requirements
├── outputs/                Sample results from the 8 agents
└── ui/
    ├── landing.html        Landing page
    ├── login.html          Sign-in page
    └── app.html            AgentForge studio
```

## FAQ

### What is a multi-agent workflow?

It is a job split between several AI agents, each with one role and each building on the work before it. Here the architect reads the requirements, the developer reads the architecture, and three reviewers check the same code before the last agent writes its report.

### How do I use my own requirements?

Edit `inputs/requirements.md`, pass another file with `--requirements`, or type them into the web studio.

### What happens when a Groq key hits its rate limit?

The key rotator moves to the next key. Put extra keys in `GROQ_API_KEY_2` to `GROQ_API_KEY_10` in your `.env` file.

### Is Supabase required?

No. Without Supabase keys the agents still run, and only the run log and account sign-in are missing. Use the guest button to open the studio.

### Can I ship the generated code as it is?

Treat it as a first draft. The agents read text and do not run the code, so run the tests and review the result before you use it.

## Author

[Massna Ijaz](https://github.com/massna-ijaz), Machine Learning Engineer and Computer Vision Researcher. Portfolio: [massna-ijaz-portfolio.vercel.app](https://massna-ijaz-portfolio.vercel.app)
