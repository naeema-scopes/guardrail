# Guardrail

Real-time AI code review for agentic coding sessions. Watches your file system as an AI agent writes code and flags issues before they get committed.

*This is a portfolio project built to demonstrate Python CLI tooling, real-time systems, static analysis, LLM integration, and WebSocket-driven dashboards.*

## How It Works

Guardrail monitors a directory for file changes, extracts git diffs, and runs each change through two analysis layers:

1. **Static rules**  - regex and AST-based checks for hardcoded secrets, anti-patterns, debug statements, SQL injection, and security vulnerabilities
2. **LLM review**  - sends diffs to an LLM (Anthropic or OpenAI) for deeper analysis of architecture concerns, logic bugs, and redundancies

Results stream to a web dashboard via WebSocket, or print directly in your terminal.

```
File change detected
      |
      v
  Git diff extraction (GitPython)
      |
      v
  Static analyzers (secrets, patterns)
      |
      v
  LLM analyzer (optional)
      |
      v
  WebSocket broadcast --> React dashboard
      |
  Rich terminal output
```

## Tech Stack

**Backend:** Python, FastAPI, watchdog, GitPython, Click, Rich

**Analysis:** AST parsing, regex patterns, Anthropic/OpenAI API

**Frontend:** React, TypeScript, TailwindCSS

## Installation

```bash
git clone https://github.com/naeema-scopes/guardrail.git
cd guardrail
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

## Usage

### Basic  - watch a directory

```bash
guardrail watch ./my-project
```

This starts the file watcher and web dashboard. Open http://localhost:8000 to see the dashboard.

### Static analysis only (no LLM)

```bash
guardrail watch ./my-project --no-llm
```

Runs secrets detection and anti-pattern checks without sending code to any external API.

### CLI only (no dashboard)

```bash
guardrail watch ./my-project --no-dashboard
```

Issues print to your terminal via Rich. No web server started.

### Quiet mode (dashboard only)

```bash
guardrail watch ./my-project --quiet
```

Suppresses terminal output. Issues only appear in the dashboard.

### Custom port and file types

```bash
guardrail watch ./my-project --port 9000 --extensions .py,.js,.ts
```

## Configuration

### Environment variables

Create a `.env` file (see `.env.example`):

```
LLM_PROVIDER=anthropic
LLM_API_KEY=your-api-key-here
WATCHED_EXTENSIONS=.py,.js,.ts,.jsx,.tsx
PORT=8000
```

### Per-project config

Create `.guardrail.yml` in your project root:

```yaml
watched_extensions:
  - .py
  - .js
  - .ts
ignored_paths:
  - dist/
  - build/
  - vendor/
```

## What It Detects

| Category | Examples | Severity |
|----------|----------|----------|
| **Secrets** | AWS keys, API keys, passwords, private keys, connection strings | Critical |
| **Anti-patterns** | bare `except:`, `eval()`/`exec()`, `shell=True`, SQL injection, debug statements | High-Critical |
| **LLM review** | Architecture issues, logic bugs, redundant code, style problems | Varies |

## Running Tests

```bash
pip install -e ".[dev]"
pytest -v
```

39 tests covering: file watcher, diff extraction, all analyzers, pipeline orchestration, session tracking, and integration flow.

## Privacy

When LLM analysis is enabled, code diffs from your project are sent to the configured LLM provider (Anthropic or OpenAI). Use `--no-llm` to disable this. Static analysis runs entirely locally.

## License

MIT
