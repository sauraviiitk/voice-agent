# Implementation plan: Voice AI agent for repair-visit confirmation

Source: Shramii AI/ML Intern Assignment 1. Time allowed: 2 days. Mock data only.

## 1. What we are building

A command-line system that "calls" the 10 customers booked for tomorrow, takes a keypress, asks
follow-up questions in Hindi or English, turns the replies into JSON, and then builds tomorrow's
schedule for 3 technicians. Freed slots go to the 4-customer waiting list. Unclear or urgent cases
go to a human. Every decision has a one-line reason.

**Approach: text simulation first.** The brief says this is enough. Microphone input is an optional
extra, started only after all 8 test cases pass. No real phone calls are made.

**Main design rule: the model understands language, plain code makes the decisions.** The LLM reads
messy replies and answers FAQ questions. Python and SQL handle keypresses, slot availability,
waiting-list order and bookings. This makes results repeatable and easy to explain in the review.

## 2. Tech stack

| Need | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Current LangGraph and LangChain need 3.11 or newer |
| Agent flow | LangGraph 1.x | Required. State, conditional routing, `interrupt()` for handoff |
| Model calls | LangChain 1.x | Required. Prompts and `with_structured_output()` |
| LLM | Gemini Flash family (free tier), name set in `.env` | Handles Hindi and Hinglish. Groq can be swapped in by config |
| JSON validation | Pydantic v2 | One schema shared by the agent, the tests and the JSONL samples |
| Embeddings | fastembed, multilingual MiniLM | Runs locally, no API quota |
| Vector store | LangChain `InMemoryVectorStore` | About 25 FAQ chunks do not need a vector database |
| Tracing | LangSmith, free Developer plan | Required |
| Relational DB | PostgreSQL 16, `psycopg` 3, plain SQL | Constraints prevent double booking. No ORM to explain |
| Document DB | MongoDB 7, `pymongo` | Transcripts and JSON vary in shape |
| Graph checkpoints | `langgraph-checkpoint-postgres` | A paused human handoff survives a restart |
| Local databases | Docker Compose | One command to start both |
| Interface | Typer + Rich | Clean terminal output for the demo video |
| Tests | pytest | 8 cases plus scheduling rules |
| Speech (optional) | faster-whisper | Local speech-to-text for Hindi and English |

Dependencies live in `pyproject.toml` and are added in the step that first uses them.

## 3. Agent flow

```mermaid
flowchart TD
    A[Load tomorrow's visits] --> B{Calls left?}
    B -- yes --> C[Calling agent: press 1, 2 or 3]
    C -- 1 or 3 --> D[Detail agent: problem, landmark, slot]
    C -- 2 cancel --> S[Save call result]
    C -- wrong key --> C
    C -- no answer, retries used --> H[Add to human queue]
    C -- do not call --> H
    D -- question --> R[RAG: FAQ and price list]
    R -- answered --> D
    R -- not in documents --> H
    D -- urgent or still unclear --> H
    D -- complete --> S
    H --> S
    S --> B
    B -- no --> E[Decision agent: free slots, fill from waiting list]
    E --> F{Human queue empty?}
    F -- no --> G[Human review: interrupt and resume]
    F -- yes --> P[Save final schedule]
    G --> P
```

- **Two levels.** The outer graph runs the day. An inner graph runs one call, so a single call
  can also be run and traced alone.
- **State** holds: visit, language, keypress, attempt counts, transcript, extracted details,
  outcome, handoff reason. The outer state holds all outcomes, the human queue and the decisions.
- **Global checks on every customer reply**, before anything else: "do not call me", safety words,
  and change of mind. The latest clear statement wins over an earlier keypress.
- **Human handoff** uses `interrupt()`. A node restarts from its first line on resume, so database
  writes go after the interrupt, and there is one interrupt per node.

## 4. The three agents

### 4.1 Calling agent
- Says the exact line: "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
- Checks the `do_not_call` flag before dialling.
- Keypress handling is plain code, with no LLM.
- Wrong key: explain and ask again, once. A second wrong key goes to a human.
- No answer: up to 2 attempts, then a human. The slot is **held**, not given away.
- Saves one `call_responses` row for every attempt, including no answer and wrong key.

### 4.2 Detail agent
- Runs after 1 or 3. Asks for the problem, the address landmark and the preferred slot.
- Asks only for what is missing. One clarifying question per field, then a human.
- Output schema:

```json
{
  "intent": "confirm | cancel | reschedule | question | do_not_call | unclear",
  "language": "hi | en | hinglish",
  "appliance": "washing machine",
  "problem": "not draining",
  "landmark": "near Shiv Mandir",
  "preferred_date": "2026-12-29",
  "preferred_slot": "S1 | S2 | S3 | S4 | null",
  "slot_is_vague": false,
  "is_urgent": false,
  "urgency_reason": null,
  "customer_question": null
}
```

- Invalid model output: retry once with the validation error, then a human. Never guess a value.
- Safety check runs twice: a Hindi/English keyword list and the model's `is_urgent`. Either one
  triggers the urgent path, so a model mistake cannot hide a burning smell.

### 4.3 Decision agent
Rules, applied in this order:
1. Confirmed with complete details: keep the slot.
2. Cancelled: free the slot.
3. Rescheduled: move the booking in one update. If the new slot is taken, the old one is kept.
4. Urgent, unclear, no answer, do not call: human queue, slot held until a human decides.
5. Each freed slot: pick a waiting customer whose appliance matches the technician's skill and who
   accepts that time. Order by priority, then longest wait. Skip `do_not_call` customers.
6. No match: leave the slot open and say why.

Reasons are built from the rule that fired, for example "Filled from waiting list: AC skill match,
accepts 16:00-18:00, waiting longest". They are always true because no model writes them.

## 5. RAG

- We write `data/faq.md` and `data/price_list.md` (about 25 short entries: visit charge, service
  hours, areas, warranty, payment, parts policy).
- Split by entry. Rewrite the question into short English, then retrieve the top 3.
- **Two gates before answering:** similarity must pass a threshold, and the model must return
  `answerable: true` with the ID of the entry it used. If either fails, the agent says it does not
  know and passes the question to a human.
- The price list has the visit charge but **states no repair totals**, because those depend on
  diagnosis. This makes test case 7 a real "not in the documents" case.

## 6. Databases

### PostgreSQL: facts that must be correct and must not conflict

| Table | Main columns |
|---|---|
| `customers` | id, name, phone, language, address, do_not_call |
| `technicians` | id, name, skills |
| `technician_slots` | technician_id, slot_date, slot_code (which slots each one works) |
| `visits` | id, customer_id, appliance, status, landmark, problem |
| `waiting_list` | id, customer_id, appliance, accepted_slots, priority, waiting_since, status |
| `call_responses` | id, visit_id, attempt, key_pressed, outcome, called_at |
| `schedule` | visit_id, technician_id, slot_date, slot_code, status, reason |

**No double booking.** The database enforces it, not the Python code:

```sql
UNIQUE (technician_id, slot_date, slot_code),
UNIQUE (visit_id),
FOREIGN KEY (technician_id, slot_date, slot_code) REFERENCES technician_slots
```

Booking uses `INSERT ... ON CONFLICT DO NOTHING RETURNING`. No row back means the slot is taken. A
test has two connections try to book the same slot at once; exactly one must win.

Demo query:

```sql
SELECT t.name, s.slot_code, c.name AS customer, v.appliance, s.status, s.reason
FROM schedule s
JOIN technicians t ON t.id = s.technician_id
JOIN visits v      ON v.id = s.visit_id
JOIN customers c   ON c.id = v.customer_id
WHERE s.slot_date = :tomorrow
ORDER BY t.name, s.slot_code;
```

### MongoDB: records whose shape changes from call to call

- `calls`: one document per call, with transcript turns, extracted JSON and model name.
- `decision_logs`: visit ID, decision, rule, reason, time.
- Demo query: `db.decision_logs.find({ decision: "human_handoff" })`

If MongoDB fails, bookings must still be right, so PostgreSQL is written first.

## 7. Mock data

Slots: S1 09-11, S2 11-13, S3 14-16, S4 16-18. Technicians work 4 + 3 + 3 slots, so 10 visits fill
tomorrow completely. A slot opens only when someone cancels or moves. The following day has free slots.

| Visit | Technician, slot | Scripted behaviour | Test case | Expected result |
|---|---|---|---|---|
| V01 | Asha S1 | Presses 1, details in Hindi | - | Confirmed |
| V02 | Ravi S2 | Presses 7, then 1 | 1 | Asked again, then confirmed |
| V03 | Imran S2 | Does not answer | 2 | 2 attempts saved, human, slot held |
| V04 | Asha S2 | Presses 1, then "Actually, I will not be home" | 3 | Confirmation withdrawn, moved to next day, S2 freed |
| V05 | Ravi S3 | "Come sometime after lunch, maybe" | 4 | Offered 14-16 or 16-18; still vague, so human |
| V06 | Ravi S1 | Asks for S3, which is full | 5 | Told it is full, offered alternatives, keeps S1 |
| V07 | Asha S3 | Burning smell | 6 | Safety advice, urgent human handoff |
| V08 | Imran S3 | "How much will the repair cost?" | 7 | Says it does not know, passed to human |
| V09 | Imran S4 | "Do not call me again" | 8 | Call ends, flag saved, never dialled again |
| V10 | Asha S4 | Presses 2 | - | Cancelled, S4 freed |

V04 and V10 free two slots, so two of the four waiting customers get in and two stay waiting with a reason.

Details worth being able to explain:
- **Case 6:** the agent says to stop using the appliance and switch it off at the mains if safe.
  It gives no repair advice.
- **Case 8:** opting out of calls is not a cancellation. The visit goes to a human, who must not phone.
- **Case 5:** the customer's old slot is never released until a new one is booked.

## 8. LangSmith traces

- **Successful trace:** V01, complete from keypress to JSON.
- **Failed trace:** a run with `--simulate-llm-failure`, where the model call errors, the retry
  fails and the case goes to a human. The README will say plainly that this failure was triggered on purpose.
- Tag runs with visit ID and test case so they are easy to find.
- Free-plan traces may be kept only about 14 days, so also save screenshots in `docs/traces/`.

## 9. Integration design (one page, no code)

`docs/integration-design.md`: one diagram plus short notes on:
- **APIs:** read bookings, update a booking, create a handoff ticket.
- **Webhooks:** in - `booking.created`, `booking.changed`, `call.status`; out - `visit.confirmed`,
  `visit.cancelled`, `handoff.created`. All signed.
- **Tables:** our tables mapped to the platform's, plus `webhook_events` and `outbox`.
- **Failures:** idempotency keys for duplicate webhooks, retry with backoff, dead-letter queue,
  outbox if the platform is down, and human fallback if the LLM or telephony is down.
- **Source of truth:** the booking platform owns bookings; we send change requests.
- **Privacy:** calling hours, do-not-call list, transcript retention period.

## 10. Repository layout

```
├── README.md  PLAN.md  pyproject.toml  docker-compose.yml  .env.example
├── src/voice_agent/
│   ├── cli.py            # seed, run-day, call, review, show-schedule
│   ├── config.py  schemas.py  llm.py
│   ├── graph/            # state.py, call_graph.py, day_graph.py
│   ├── agents/           # calling.py, detail.py, decision.py
│   ├── rag/              # index.py, answer.py
│   ├── db/               # schema.sql, seed.py, postgres.py, mongo.py
│   └── channels/         # scripted.py, typed.py, voice.py (optional)
├── data/                 # seed.json, scripts.json, faq.md, price_list.md, finetune.jsonl
├── tests/                # conftest.py, test_cases.py, test_scheduler.py, test_booking.py, test_jsonl.py
└── docs/                 # flow diagram, integration design, test results, traces
```

`tests/` uses a fake model, so it is fast and free. The published results for the 8 cases come from a
**real model run** saved to `docs/test-results.md`.

## 11. Fine-tuning samples

`data/finetune.jsonl` has 10 chat-format examples: 4 Hindi, 3 Hinglish, 3 English. They cover confirm,
cancel, reschedule, vague time, urgent, price question, change of mind and do not call. A test checks
each against the same Pydantic schema the agent uses.

## 12. Work order and commits

Commit each piece when it is written and works. Fixes get their own commits when they happen. Dates are
never edited and history is not made up afterwards. Real history will not match this list exactly, and that is fine.

**Day 1: working flow**

| # | Commit | Done when |
|---|---|---|
| 1 | `docs: add implementation plan` | Repo is on GitHub |
| 2 | `chore: project setup, env example, docker compose` | Both databases start |
| 3 | `feat(db): postgres schema with slot uniqueness` | Tables are created |
| 4 | `feat(db): seed customers, visits, technicians, waiting list` | 10 visits, 4 waiting |
| 5 | `test(db): same slot cannot be booked twice` | Two-connection test passes |
| 6 | `feat(db): mongo store for transcripts and decisions` | A document saves and loads |
| 7 | `feat: scripted and typed customer channels` | A call can be typed by hand |
| 8 | `feat(calling): keypress menu, wrong key, no answer` | Cases 1 and 2 work |
| 9 | `feat(detail): structured extraction in Hindi and English` | V01 gives valid JSON |
| 10 | `feat(graph): per-call graph with conditional routing` | One call runs end to end |
| 11 | `feat: safety, opt-out and change-of-mind checks` | Cases 3, 6, 8 work |

**Day 2: decisions, RAG and submission**

| # | Commit | Done when |
|---|---|---|
| 12 | `feat(detail): vague and full slot handling` | Cases 4 and 5 work |
| 13 | `feat(rag): FAQ and price list with refusal` | Case 7 works; a known question is answered |
| 14 | `feat(decision): scheduling and waiting list` | Two freed slots are filled |
| 15 | `feat(graph): day graph with human review` | Pause and resume works |
| 16 | `feat: langsmith tracing and failure flag` | Both traces are visible |
| 17 | `test: all 8 assignment cases` | All pass |
| 18 | `data: fine-tuning samples with validation` | 10 valid lines |
| 19 | `docs: integration design and flow diagram` | Fits one page |
| 20 | `docs: README, test results, trace links` | A fresh clone runs from the README |
| 21 | `feat(voice): microphone input` (optional) | Only if everything above is done |

If time runs short, cut in this order: voice input, terminal styling, Groq option. Never cut the test
cases, the uniqueness constraint or the README.

## 13. Demo video (3 minutes)

| Time | Show |
|---|---|
| 0:00-0:20 | Problem and flow diagram |
| 0:20-1:20 | V01 in Hindi, then V07 burning smell |
| 1:20-2:00 | Full day run, human review, final schedule with reasons |
| 2:00-2:30 | SQL query, Mongo document and handoff query |
| 2:30-3:00 | The two LangSmith traces |

## 14. Coverage of the marking scheme

| Area | Marks | Covered by |
|---|---|---|
| Test cases | 30 | Sections 4 and 7, commits 8-17 |
| Working agent flow | 25 | Section 3, commits 10 and 15 |
| LangGraph, RAG, databases | 20 | Sections 3, 5, 6 |
| Integration design | 15 | Section 9 |
| Code clarity and docs | 10 | Sections 10 and 12 |

Submission checklist: repo and README, demo video, two traces, flow diagram, integration page,
8 test results, 10 JSONL samples, table schema, SQL query, saved Mongo document, Mongo query,
explanation of which data goes in which database.

## 15. Questions to be ready for in the review

- Why is scheduling done in code and not by the LLM?
- What happens if two processes book the same slot at the same moment?
- Why two databases, and what if one is down?
- How does RAG decide that it does not know?
- What happens inside LangGraph between `interrupt()` and resume?
- Why does an unanswered call not free the slot?

## 16. Needed before starting

- Python 3.12, Git, and Docker Desktop (or free Neon and MongoDB Atlas accounts instead)
- Gemini API key and LangSmith API key, kept only in `.env`, which is git-ignored
- An empty GitHub repository
