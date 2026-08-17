# 🤖 Multi-Agent Software Development Workflow using CrewAI

An autonomous **8-agent AI software engineering team** built with [CrewAI](https://crewai.com), featuring an interactive **Web App Studio**, real-time DAG pipeline execution, **Groq Multi-Key Rotation Pool**, and **Supabase** run logging.

---

## 🏗️ Architecture Flow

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
                          │ (Production Python Code)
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

---

## 🧠 8 Specialized AI Agents

| Agent | Role | Responsibility |
|---|---|---|
| **Agent 1** | Requirement Extractor | Extracts structured functional/non-functional features, user roles, data entities, and acceptance criteria |
| **Agent 2** | System Architect | Designs system architecture, ASCII diagrams, tech stack choices, and REST API endpoints |
| **Agent 3** | Senior Developer | Writes production Python code (FastAPI, SQLAlchemy ORM, JWT auth, Pydantic models) |
| **Agent 4** | QA Tester | Generates complete pytest unit & integration test suites, edge cases, and ranked bug report |
| **Agent 5** | Security Reviewer | OWASP Top 10 audit, CWE mappings, JWT flaws, SQL injection, and secure remediation code |
| **Agent 6** | Performance Reviewer | Detects algorithmic complexity bottlenecks, N+1 query loops, missing indexes, and async pooling |
| **Agent 7** | Maintainability Reviewer | Audits SOLID principles, DRY compliance, modular coupling, and clean code refactoring |
| **Agent 8** | Test Coverage Reviewer | Synthesizes all findings into a Test Coverage Gap Matrix, testability refactoring, and final report |

---

## 🚀 Quick Start

### 1. Clone & Setup Virtual Environment
```bash
git clone https://github.com/massssssssssna/Multi-Agent-Software-Development-Workflow-using-CrewAI.git
cd Multi-Agent-Software-Development-Workflow-using-CrewAI

# Create virtual environment (Python 3.11 - 3.13)
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Linux / Mac

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables
Copy `.env.example` to `.env` and add your Groq API key(s):
```bash
cp .env.example .env
```

### 3. Run the Interactive Web Studio & Chatbot
```bash
python server.py
```
Open **[http://localhost:8000](http://localhost:8000)** in your browser!

### 4. Or Run via CLI
```bash
python main.py
```

---

## 📁 Project Structure

```
.
├── .env.example            ← Environment template
├── .gitignore
├── requirements.txt
├── main.py                 ← CLI CrewAI pipeline runner
├── server.py               ← Interactive Web App & SSE streaming server
├── README.md
├── supabase_setup.sql      ← SQL schema for Supabase logging
├── config/
│   ├── agents.yaml         ← Agent definitions
│   └── tasks.yaml          ← Task definitions
├── src/
│   ├── crew.py             ← Multi-agent crew assembly
│   ├── key_rotator.py      ← Groq multi-key rate-limit protection
│   ├── pipeline_engine.py  ← Real-time DAG streaming engine
│   ├── agents/             ← 8 Agent factory functions
│   ├── tasks/              ← Task definitions
│   └── tools/              ← File & custom tools
├── inputs/
│   └── requirements.md     ← Input requirements document
├── outputs/                ← All 8 generated engineering artifacts
└── ui/
    └── index.html          ← Modern Web App & Real-Time Pipeline UI
```

