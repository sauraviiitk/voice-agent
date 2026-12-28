# Integration design

How the agent would plug into an existing booking platform. Design only, nothing here is built.

**Main rule:** the booking platform owns the bookings. We keep a working copy, ask the platform to
change a booking, and tell the customer it is done only after the platform accepts.

```mermaid
flowchart LR
    BP[Booking platform<br/>source of truth]
    TEL[Telephony<br/>Twilio or Exotel]
    AG[Voice agent<br/>LangGraph workers]
    IN[Webhook receiver] --> Q[Job queue] --> AG
    BP -- booking.created, booking.changed --> IN
    TEL -- call.status, key or speech --> IN
    AG -- place call --> TEL
    AG <--> PG[(PostgreSQL<br/>facts, outbox)]
    AG --> MG[(MongoDB<br/>transcripts, decisions)]
    PG -- outbox sender --> BP
    AG -- handoff ticket --> HD[Human team dashboard]
    HD -- decision --> IN
```

| APIs | Purpose |
|---|---|
| `GET /bookings?date=` | Load tomorrow's visits each evening |
| `GET /technicians/{id}/slots?date=` | Refresh free slots |
| `PATCH /bookings/{id}` with `If-Match: version` | Confirm, move or cancel. Rejected if someone else changed it |
| `POST /handoffs` (ours) | Open a case with reason, transcript link and urgency |

| Webhooks | Events |
|---|---|
| In | `booking.created`, `booking.changed`, `call.status`, `handoff.resolved` |
| Out | `visit.confirmed`, `visit.rescheduled`, `visit.cancelled`, `handoff.created` |

All webhooks are signed (HMAC with a timestamp) and carry a unique `event_id`.

**Database tables.** Our `customers`, `visits`, `technicians`, `technician_slots` and `schedule` each
get an `external_id` and `version` from the platform. `waiting_list` and `call_responses` stay ours.
Two new tables: `webhook_events` (`event_id` primary key, payload, processed_at) and `outbox`
(`id`, `idempotency_key`, payload, attempts, next_try_at, sent_at).

| Failure | What happens |
|---|---|
| Same webhook arrives twice | `event_id` already exists, so it is ignored |
| Platform is down | The change waits in `outbox`, written in the same transaction as our own change. Retry after 1, 5 and 30 minutes, then a dead-letter list and an alert |
| Slot was taken meanwhile | Platform answers 409. We refresh the slots and offer others, or hand over to a human |
| Call drops or phone network fails | `call.status` counts as one attempt. After two, a human. The slot stays held |
| Model is down or gives bad JSON | One retry, then a human. Danger and opt-out rules work without the model |
| MongoDB is down | Bookings go on. Only transcripts are lost, and an alert is raised |
| Worker crashes | LangGraph continues from its PostgreSQL checkpoint |

**Privacy.** Call only between 9 am and 8 pm. Check `do_not_call` right before each dial. Keep phone
numbers out of prompts, traces and transcripts. Delete transcripts after 90 days.
