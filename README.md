# Voice AI agent for repair visits

Calls the 10 customers booked for tomorrow, collects details in Hindi or English, and builds the
schedule for 3 technicians. Freed slots go to a waiting list. Urgent or unclear cases go to a human.
Text simulation with mock data: no real phone calls are made.

**Main design rule: the model understands language, plain code makes the decisions.** The model turns
messy replies into JSON and answers FAQ questions. Python and SQL handle keys, slots and bookings, so
the same calls always give the same schedule.

| Document | Content |
|---|---|
| [docs/flow-diagram.md](docs/flow-diagram.md) | The two LangGraph graphs |
| [docs/integration-design.md](docs/integration-design.md) | One page: how it plugs into a booking platform |
| `docs/test-results.md` | Results of the 8 test cases, written by `voice-agent report` |
| [data/finetune.jsonl](data/finetune.jsonl) | 10 training samples |
| [PLAN.md](PLAN.md) | The original plan |

## Setup (Windows PowerShell)

Needs Python 3.11 or newer and Docker Desktop.

```powershell
py -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env
docker compose up -d --wait
```

Put your keys in `.env`: `GOOGLE_API_KEY` from [Google AI Studio](https://aistudio.google.com/apikey)
and `LANGSMITH_API_KEY` from [LangSmith](https://smith.langchain.com). To use Groq instead, set
`GROQ_API_KEY` and `LLM_MODEL=groq:openai/gpt-oss-120b`.

The first FAQ question downloads a small embedding model (about 220 MB).

## Run

```powershell
.\.venv\Scripts\activate
voice-agent seed            # reset the mock data
voice-agent run-day         # call everyone, build the schedule, pause for a human
voice-agent report          # write docs/test-results.md
voice-agent review          # decide the waiting cases: confirm, cancel or hold
voice-agent show-schedule   # SQL: schedule by technician
voice-agent show-logs       # MongoDB: one document and the cases sent to a human
```

One call at a time:

```powershell
voice-agent call V01                                    # you type the customer's replies
voice-agent call V07 --scripted                         # the scripted customer
voice-agent call V01 --scripted --simulate-llm-failure  # the failed trace
voice-agent call V01 --voice                            # microphone, after: pip install -e ".[voice]"
```

`--voice` speaks with the voices installed in Windows. Hindi speech output needs a Hindi voice.

Tests use a fake model and their own databases, so they need no keys:

```powershell
python -m pytest
```

## The three agents

| Agent | Job | File |
|---|---|---|
| Calling | Plays the menu, reacts to the key, saves every attempt. No model | [calling.py](src/voice_agent/agents/calling.py) |
| Detail | Asks for problem, landmark and slot. Turns replies into JSON, answers questions with RAG | [detail.py](src/voice_agent/agents/detail.py) |
| Decision | Keeps, moves, frees or holds slots. Fills from the waiting list and gives a reason. No model | [decision.py](src/voice_agent/agents/decision.py) |

## The 8 test cases

| Case | Customer | What the system does |
|---|---|---|
| 1 | Presses 7 | Saves the wrong key and plays the menu again. A second wrong key goes to a human |
| 2 | Does not answer | Tries twice, saves both, then a human. The slot is held, not given away |
| 3 | Presses 1, then "Actually, I will not be home" | The latest statement wins. Asks for a new time and moves the visit |
| 4 | "Come sometime after lunch, maybe" | Never guesses. Asks for an exact slot once more, then a human |
| 5 | Asks for a full slot | Says it is full and offers free ones. The old slot is kept until a new one is booked |
| 6 | Burning smell | Tells the customer to stop using it, and puts the case first in the human queue |
| 7 | "How much will the repair cost?" | Says it does not know, finishes the call and passes the question to a human |
| 8 | "Do not call me again" | Ends the call, saves the flag and never dials again. The visit is not cancelled: a human decides |

## Why two databases

**PostgreSQL holds facts that must be correct and must not conflict**: customers, visits, technicians,
waiting list, call responses and the schedule. They have a fixed shape, refer to each other, and change
together in one transaction. See [schema.sql](src/voice_agent/db/schema.sql).

**MongoDB holds records whose shape changes from call to call**: transcripts, extracted JSON and decision
logs. A call can have 2 turns or 12, and new fields need no migration. They are written once and read whole.

PostgreSQL is always written first. If MongoDB is down, log entries are lost but bookings stay right.

**The same slot cannot be booked twice** because the database refuses it, not because Python checks first:

```sql
CONSTRAINT one_visit_per_slot UNIQUE (technician_id, slot_date, slot_code)
```

A test lets two connections try to book one slot at the same moment. Exactly one wins.

Tomorrow's schedule by technician:

```sql
SELECT t.name, s.slot_code, c.name AS customer, v.appliance, s.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v      ON v.id = s.visit_id
JOIN customers c   ON c.id = v.customer_id
WHERE s.slot_date = CURRENT_DATE + 1
ORDER BY t.name, s.slot_code;
```

Cases sent to a human:

```js
db.decision_logs.find({ decision: "human_handoff" })
```

To run them by hand:

```powershell
docker compose exec postgres psql -U voice -d voice_agent
docker compose exec mongo mongosh voice_agent
```

## RAG

The [FAQ](data/faq.md) and [price list](data/price_list.md) have 20 short entries, embedded on this
computer. An answer must pass two gates: the closest entries must be similar enough, and the model must
say that one of them directly answers the question and name it. Otherwise the agent admits it does not
know. Similarity alone is not enough: "How much will the repair cost?" is close to the warranty and visit
charge entries, but none of them answers it.

## LangSmith traces

- Successful trace: `voice-agent call V01 --scripted`. Link: _to be added_
- Failed trace: `voice-agent call V01 --scripted --simulate-llm-failure`. Link: _to be added_

The failure is triggered on purpose. Both model tries fail, the case goes to a human and the slot is held.

## Known limits

- Customers from the waiting list are placed by the times they accepted earlier. They are not called again.
- The danger check prefers false alarms: "there is no burning smell" also goes to a human.
- Only tomorrow and the day after have technician slots.
