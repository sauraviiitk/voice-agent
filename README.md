<div align="center">

# 📞 Voice AI Agent for Repair Visits

**Calls customers, confirms tomorrow's repair visit in Hindi or English, and builds the technician schedule.**

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1.x-1C3C3C)
![LangChain](https://img.shields.io/badge/LangChain-1.x-1C3C3C?logo=langchain&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-Flash--Lite-8E75B2?logo=googlegemini&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-7-47A248?logo=mongodb&logoColor=white)

[🎬 Demo video](https://drive.google.com/file/d/19T_GXaCxr-d6dWjJXYd5HrEBiMezJd0b/view?usp=sharing) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Test cases](#the-8-test-cases) · [Databases](#databases) · [Integration design](docs/integration-design.md)

</div>

---

A home appliance repair service has **10 visits** booked for tomorrow, **3 technicians** and **4 customers
on a waiting list**. This system calls each customer, collects the details, gives freed slots to waiting
customers and sends urgent or unclear cases to a human. Every decision has a one-line reason.

It is a text simulation with mock data. No real phone calls are made.

> **Main design rule: the model understands language, plain code makes the decisions.**
> The model turns messy replies into JSON and answers FAQ questions. Python and SQL handle key presses,
> slots and bookings, so the same call results always give the same schedule.

## Submission contents

| Item | Where |
|---|---|
| 🎬 Demo video | [Watch on Google Drive](https://drive.google.com/file/d/19T_GXaCxr-d6dWjJXYd5HrEBiMezJd0b/view?usp=sharing) |
| 🧭 Flow diagram | [docs/flow-diagram.md](docs/flow-diagram.md) |
| 🔌 Integration design, one page | [docs/integration-design.md](docs/integration-design.md) |
| ✅ Results of the 8 test cases, with transcripts | [docs/test-results.md](docs/test-results.md) |
| 🎓 10 fine-tuning samples | [data/finetune.jsonl](data/finetune.jsonl) |
| 🗄️ PostgreSQL table schema | [schema.sql](src/voice_agent/db/schema.sql) |
| 📈 LangSmith traces | [See below](#langsmith-traces) |

## How it works

```mermaid
flowchart LR
    V([10 visits]) --> C[Calling agent<br/>press 1, 2 or 3]
    C -- 1 or 3 --> D[Detail agent<br/>problem, landmark, slot]
    D <-- question --> R[RAG<br/>FAQ and price list]
    C -- 2, no answer,<br/>wrong key --> S[Decision agent<br/>schedule and waiting list]
    D --> S
    S -- urgent or unclear --> H[Human review<br/>pause and resume]
    S --> F([Final schedule])
    H --> F
```

| Agent | What it does | Uses the model? |
|---|---|:---:|
| [**Calling**](src/voice_agent/agents/calling.py) | Plays the menu, reacts to the key and saves every attempt | No |
| [**Detail**](src/voice_agent/agents/detail.py) | Asks for the problem, landmark and time slot, turns replies into JSON and answers questions | Yes |
| [**Decision**](src/voice_agent/agents/decision.py) | Keeps, moves, frees or holds slots, then fills open ones from the waiting list | No |

- **Safety first.** Burning smells, smoke, shocks and "do not call me" are caught by plain rules before the
  model is asked, so they work even when the model is down.
- **Human handoff survives a restart.** LangGraph saves its state in PostgreSQL after every step.
- **Nothing is guessed.** A vague time is asked about once more, then a human decides.

## Quick start

You need Python 3.11 or newer and Docker Desktop. The commands are for Windows PowerShell.

**1. Install and start the databases**

```powershell
git clone https://github.com/sauraviiitk/voice-agent.git
cd voice-agent
py -m venv .venv
.\.venv\Scripts\activate
python -m pip install -e ".[dev]"
copy .env.example .env
docker compose up -d --wait
```

**2. Add your keys to `.env`**

| Key | Where to get it |
|---|---|
| `GOOGLE_API_KEY` | [Google AI Studio](https://aistudio.google.com/apikey) |
| `LANGSMITH_API_KEY` | [LangSmith](https://smith.langchain.com) settings. Optional, only for traces |

**3. Run the whole day**

```powershell
voice-agent seed            # load the mock data
voice-agent run-day         # call everyone, then pause for a human
voice-agent review          # decide each waiting case: confirm, cancel or hold
voice-agent show-schedule   # final schedule by technician
```

The first question from a customer downloads a small embedding model (about 220 MB). Run `seed` again on a
new day, because the visits are booked for "tomorrow".

<details>
<summary><b>More commands</b></summary>

```powershell
voice-agent show-logs                                   # a MongoDB document and the human cases
voice-agent report                                      # rewrite docs/test-results.md
voice-agent call V02                                    # you play the customer by typing
voice-agent call V07 --scripted                         # one scripted customer
voice-agent call V01 --scripted --simulate-llm-failure  # make the model fail on purpose
python -m pytest                                        # tests: no keys needed, databases must run
```

**Microphone (optional).** Run `python -m pip install -e ".[voice]"`, then `voice-agent call V02 --voice`.
Speech output uses the voices installed in Windows, so Hindi needs a Hindi voice.

</details>

## The 8 test cases

All 8 cases ended as expected with the real Gemini model. See the [full transcripts](docs/test-results.md).

| # | Customer | What the system does |
|:---:|---|---|
| 1 | Presses 7 | Saves the wrong key and plays the menu again. A second wrong key goes to a human |
| 2 | Does not answer | Tries twice, saves both, then a human. The slot is held, not given away |
| 3 | Presses 1, then "Actually, I will not be home" | The latest statement wins. Asks for a new time and moves the visit |
| 4 | "Come sometime after lunch, maybe" | Asks for an exact slot once more, then a human |
| 5 | Asks for a full slot | Says it is full and offers free ones. The old slot is kept until a new one is booked |
| 6 | Reports a burning smell | Tells the customer to stop using it and puts the case first in the human queue |
| 7 | "How much will the repair cost?" | Says it does not know, finishes the call and passes the question to a human |
| 8 | "Do not call me again" | Ends the call and never dials again. The visit is not cancelled: a human decides |

<details>
<summary><b>Example: a Hindi reply turned into JSON</b></summary>

> एसी ठंडा नहीं कर रहा है। घर शिव मंदिर के पास है। सुबह 9 से 11 बजे का समय ठीक है।

```json
{
  "intent": "confirm",
  "language": "hi",
  "appliance": "ac",
  "problem": "not cooling",
  "landmark": "Shiv Mandir",
  "preferred_date": "2026-12-29",
  "preferred_slot": "S1",
  "slot_is_vague": false,
  "is_urgent": false
}
```

</details>

## Databases

| | PostgreSQL | MongoDB |
|---|---|---|
| **Stores** | Customers, visits, technicians, waiting list, call responses, schedule | Call transcripts, extracted JSON, decision logs |
| **Why here** | These facts must be correct and must not conflict. They have a fixed shape, refer to each other and change together in one transaction | The shape changes from call to call. A call can have 2 turns or 12, and new fields need no migration |

PostgreSQL is always written first. If MongoDB is down, log entries are lost but bookings stay right.

**The same technician slot cannot be booked twice.** The database itself refuses it:

```sql
CONSTRAINT one_visit_per_slot UNIQUE (technician_id, slot_date, slot_code)
```

A test lets two connections try to book one slot at the same moment, and exactly one wins.

<details>
<summary><b>SQL: tomorrow's schedule by technician</b></summary>

```powershell
docker compose exec postgres psql -U voice -d voice_agent
```

```sql
SELECT t.name, s.slot_code, c.name AS customer, v.appliance, s.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v      ON v.id = s.visit_id
JOIN customers c   ON c.id = v.customer_id
WHERE s.slot_date = CURRENT_DATE + 1
ORDER BY t.name, s.slot_code;
```

</details>

<details>
<summary><b>MongoDB: cases sent to a human</b></summary>

```powershell
docker compose exec mongo mongosh voice_agent
```

```js
db.decision_logs.find({ decision: "human_handoff" })
```

</details>

## RAG

The [FAQ](data/faq.md) and [price list](data/price_list.md) have 20 short entries, embedded locally. An
answer must pass two gates:

1. **Similarity:** the closest entries must be close enough to the question.
2. **Proof:** the model must say that an entry directly answers the question, and name that entry.

If either gate fails, the agent says it does not know and passes the question to a human. Similarity alone
is not enough: "How much will the repair cost?" is close to the warranty and visit charge entries, but
neither answers it.

## LangSmith traces

| Trace | Command | Link |
|---|---|---|
| Successful | `voice-agent call V01 --scripted` | [Open trace](https://smith.langchain.com/public/61e532a8-04cb-45c2-bdd4-3a44e303a06f/r/01a2bcca-ef9d-70de-87dd-f0572eb0cd19?start_time=2026-12-28T13%3A15%3A45.949715Z) |
| Failed | `voice-agent call V01 --scripted --simulate-llm-failure` | [Open trace](https://smith.langchain.com/public/74b41ad1-2a51-4a73-ab41-503621882866/r/01a2bccb-3618-7543-a639-a4346a097979?start_time=2026-12-28T13%3A16%3A03.992363Z) |

The failure is triggered on purpose: both model tries fail, the case goes to a human and the slot is held.

## Project structure

```text
src/voice_agent/
├── agents/       calling, detail and decision agents
├── graph/        LangGraph: one call, and the whole day
├── rag/          search and answers from the FAQ and price list
├── db/           PostgreSQL schema and queries, MongoDB logs, mock data loader
├── llm.py        prompts, structured output and retry
├── rules.py      danger and "do not call" checks
├── schemas.py    the JSON format
└── cli.py        the commands
data/             mock data, customer scripts, FAQ, price list, fine-tuning samples
docs/             flow diagram, integration design, test results
tests/            tests with a fake model
```

## Known limits

- Waiting customers are placed by the times they accepted earlier. They are not called again.
- The danger check prefers false alarms: "there is no burning smell" also goes to a human.
- Only tomorrow and the day after have technician slots.
