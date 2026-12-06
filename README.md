# 🧠 Cortex Lite

**A personal ops assistant.** It tracks your daily metrics, habits and journal, pulls your Todoist activity, asks an LLM to find patterns in the data, and sends you a daily digest on Telegram.

Built as a lightweight version of **Cortex**, the personal system I use every day.

![CI](https://github.com/kerrbox445/cortex-lite/actions/workflows/ci.yml/badge.svg)

---

## What it does

| | |
|---|---|
| **Track** | Log sleep, energy, mood and habits in one line: `/log sleep=7.5 energy=6 workout` |
| **Journal** | Quick notes from Telegram or the terminal: `/journal Shipped v1 today` |
| **Integrate** | Reads completed, due and overdue tasks from the Todoist API v1 |
| **Analyze** | Sends the last N days to an LLM and gets back one pattern, one win and one action for tomorrow |
| **Automate** | Delivers a daily digest to Telegram at a set time. The digest still sends if the AI step fails |

## Example digest

```
🧠 Cortex Daily Digest 2026-12-06

Trackers
• Sleep (hours): 6
• Energy: 5
• Habits: 2/4
• Missed: Reading, No phone first hour

Todoist
• Completed today: 7
• Overdue: 2

Insight
Your energy dropped to 4-5 on the three days you slept under 6.5 hours
(Dec 2, 4, 5), and those were also your lowest task days (2-3 done vs 7 avg).
Workout streak is at 4 days, the longest this month.
Tomorrow: in bed by 23:30 and do the hardest task before checking Telegram.
```

## Architecture

```mermaid
flowchart LR
    U[You] -->|/log /journal| BOT[Telegram bot<br/>main.py]
    U -->|cortex log| CLI[CLI<br/>cli.py]
    BOT --> TRK[tracker_handler]
    CLI --> TRK
    TRK --> DB[(SQLite)]

    JOB[JobQueue<br/>daily at DIGEST_TIME] --> DIG[digest_handler]
    DB --> DIG
    TD[Todoist API v1] --> DIG
    DIG -->|prompt| AI[ai_handler<br/>LLMProvider]
    AI -->|insight| DIG
    DIG -->|HTML digest| BOT
```

The AI workflow in `digest_handler.py` runs in four steps:

1. **Collect**: metrics, habits and journal from SQLite, plus completed and overdue tasks from Todoist
2. **Build prompt**: compact one-line-per-day text, injected into `prompts/daily_insight.md`
3. **Generate**: `LLMProvider.complete(prompt)`
4. **Deliver**: format as Telegram HTML, split long messages, send

## Design choices

1. **Config-driven trackers.** Habits and metrics live in `config/trackers.json`, so adding "water" or "meditation" needs no code change.
2. **Pluggable LLM.** The app only talks to the `LLMProvider` interface. The default runs the local Claude Code CLI (`claude -p`) through `subprocess`, so it uses an existing Claude subscription instead of a paid API key. Adding OpenAI, Anthropic API or Ollama is one class in `ai_handler.py`.
3. **Graceful degradation.** No Todoist token means Todoist is skipped. If the LLM fails, the digest still sends without the insight. One broken integration never kills the daily message.
4. **Owner-only bot.** Every command checks `OWNER_CHAT_ID`. It's a personal tool, not a public bot.
5. **Non-blocking AI calls.** The CLI call runs through `asyncio.to_thread` so the bot keeps answering while the model thinks.

## Project structure

```
cortex-lite/
├── main.py                  # Telegram bot + daily digest job
├── cli.py                   # same features from the terminal
├── config/trackers.json     # your habits and metrics
├── prompts/daily_insight.md # the insight prompt
├── modules/
│   ├── constants.py         # env, paths, logger
│   ├── database_handler.py  # SQLite
│   ├── tracker_handler.py   # parse and save /log input
│   ├── todoist_handler.py   # Todoist API v1
│   ├── ai_handler.py        # LLMProvider + Claude CLI provider
│   ├── digest_handler.py    # collect > prompt > generate > format
│   └── utils.py
└── tests/                   # pytest, no network, fake LLM
```

## Setup

Needs Python 3.11+. [Claude Code](https://docs.claude.com/en/docs/claude-code/overview) is optional; without it everything works except the insight.

```bash
git clone https://github.com/kerrbox445/cortex-lite.git
cd cortex-lite
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
cp .env.example .env            # then fill in your tokens
```

**Run the bot**

```bash
python main.py
```

**Or use the CLI**

```bash
python cli.py log sleep=7.5 energy=6 workout reading
python cli.py journal "Felt sharp in the morning, crashed after lunch"
python cli.py insight --days 7
python cli.py digest            # print the digest
python cli.py digest --send     # send it to Telegram
```

## Tests

```bash
pip install -r requirements-dev.txt
ruff check .
pytest -v
```

Tests use a temporary SQLite file, a stubbed Todoist and a fake LLM provider, so they run offline in about a second. CI runs lint and tests on Python 3.11 and 3.12 for every push.

## Roadmap

- [ ] Weekly review digest (Sunday)
- [ ] Anthropic API provider for servers without the CLI
- [ ] Trend charts sent as images

## Author

**Anas Sebbar**, community and automation builder. [LinkedIn](https://www.linkedin.com/in/anas-sebbar-b793b7158/)
