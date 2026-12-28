# Flow diagram

Two LangGraph graphs. The outer one runs the day, the inner one runs a single phone call.

## The day ([day_graph.py](../src/voice_agent/graph/day_graph.py))

```mermaid
flowchart TD
    S([Tomorrow's 10 visits]) --> C[call_next<br/>runs one call graph]
    C -- customers left --> C
    C -- all called --> D[decide<br/>Decision agent: keep, move, free or hold,<br/>then fill freed slots from the waiting list]
    D -- cases for a human --> H[human_review<br/>interrupt: pause until confirm, cancel or hold]
    H -- more cases --> H
    D -- none --> F
    H -- done --> F[finish<br/>fill slots the human freed,<br/>explain what is left over]
    F --> E([Final schedule])
```

The state is saved in PostgreSQL after every step. A run that crashes continues with the next
customer, and a paused review can be finished in another terminal or after a restart.

## One call ([call_graph.py](../src/voice_agent/graph/call_graph.py))

```mermaid
flowchart TD
    S([Visit]) --> M[call_customer<br/>Calling agent: press 1, 2 or 3]
    M -- first wrong key or no answer --> M
    M -- 1 or 3 --> A[ask_details<br/>Detail agent: problem, landmark, slot]
    M -- 2, second wrong key or no answer,<br/>danger, do not call --> X
    A --> U[understand_reply<br/>safety and opt-out rules first,<br/>then the model turns the reply into JSON]
    U -- something missing or vague --> A
    U -- question --> R[answer_from_faq<br/>RAG: FAQ and price list]
    R -- details missing --> A
    R -- details complete --> K
    U -- complete --> K[check_slot<br/>keep the slot or move the booking]
    K -- slot is full --> A
    U -- danger, do not call, cancel,<br/>still unclear, model failed --> X
    K -- booked --> X[close_call<br/>say goodbye, save to PostgreSQL and MongoDB]
    X --> E([Outcome: confirmed, rescheduled,<br/>cancelled or needs_human])
```

A question that is not in the documents does not end the call. The agent says it does not know,
collects the other details and the case then goes to a human.
