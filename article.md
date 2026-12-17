# How Hindsight Helped Me Build an Agent That Remembers

I built PACTLINE around a familiar failure mode in conversational AI: the answer can be good in the moment, but the next conversation often starts as if the previous one never happened. That is awkward for a client relationship. The important detail may not be a fact about a company; it may be a promise we made, a dependency that has stalled twice, or a preference someone mentioned weeks earlier.

PACTLINE is my client relationship and commitment intelligence application. Its source is [Pactline_vectorize-io on GitHub](https://github.com/pavansaig2103/Pactline_vectorize-io). SQLite stores operational records; Hindsight provides contextual memory.

## Why a conversation needs memory

A language model request is bounded by the context supplied to it. Unless an application brings earlier information into a later request, the model cannot reliably account for what happened before. A larger transcript is not enough: conversations accumulate, relevant passages become harder to locate, and a transcript does not represent the current state of a promise.

That distinction matters in client work. “We will send the pilot by November 20” is a commitment with an owner, deadline and status. “Security approval is still waiting on the documents we have not sent” is context that links multiple conversations and explains a blocker. I use [Hindsight](https://github.com/vectorize-io/hindsight) as the memory layer, with its [documentation](https://hindsight.vectorize.io/) describing the retain, recall and reflect operations. The project’s framing of [agent memory](https://vectorize.io/what-is-agent-memory) is helpful here: memory is a system capability around the model, not simply a longer prompt.

## Records and contextual memory have different jobs

A conventional database is still essential. SQLite gives PACTLINE explicit rows for clients, interactions, commitments, operation status and audit history. I can query “show commitments marked Blocked,” update a status, associate a commitment with the interaction that introduced it, and preserve the value that a person last set.

But a database row alone does not answer an open-ended question such as “What has delayed this integration over the last two weeks?” I could build keyword queries and custom joins over every transcript, but then I would be implementing a separate retrieval and synthesis system. Hindsight provides a contextual memory interface: retain information against a client-specific bank, then ask for relevant evidence later. It complements the structured records; it does not replace them.

In PACTLINE, SQLite remains authoritative for commitment status and other application fields. Hindsight supplies retrieved contextual evidence. The answer-generation prompt receives both and is instructed to say when information is unavailable and distinguish evidence from recommendations.

## The architecture I actually built

The frontend is a Next.js App Router application using React and TypeScript, calling a Python FastAPI backend. SQLAlchemy maps data into SQLite, Groq (configured as `openai/gpt-oss-120b`) handles extraction and answer generation, and the official `hindsight-client` package (version 1.3.2) calls Hindsight Cloud. API keys stay in backend configuration.

Each client’s memory bank ID is derived from the configured demo tenant ID and the client UUID. The caller does not supply a bank ID. The backend checks for a bank before creating it, then records memory operations—including whether they succeeded or failed—in SQLite. This gives the interface an operation trail without treating a failed remote call as a successful memory write.

> **[Insert architecture diagram here]** Show the Next.js UI calling FastAPI; FastAPI writing client, interaction and commitment records to SQLite; and the backend sending retain/recall/reflect requests to Hindsight Cloud. Include Groq on the extraction and answer paths. Label SQLite as the source of structured commitment state and Hindsight as contextual memory.

![PACTLINE dashboard overview showing the seeded client portfolio and commitment health](screenshots/dashboard-overview.png)

*Live local dashboard backed by the seeded SQLite database: seven clients, fifteen interactions, and thirteen commitments. Northstar Logistics remains in the portfolio alongside five additional example clients.*

![PACTLINE commitments view with editable statuses](screenshots/commitments.png)

*The commitments screen reads the same SQL records and lets the user update each status.*

For a new interaction, the backend stores it, asks Groq to extract facts, commitments, blockers and concerns, then builds and retains Hindsight content. Bank IDs are deterministic:

```python
def bank_id(client:Client):
    raw=f"{TENANT}:{client.id}".encode()
    return "pactline_"+hashlib.sha256(raw).hexdigest()[:24]
```

The retain payload includes client, interaction type and timestamp, original text, and extracted facts, blockers and concerns. Extracted commitments go into SQL. Status changes are manual and logged.

## Retain, recall and reflect in the workflow

Retain is used during interaction processing and by a direct memory endpoint. The Hindsight service wrapper makes the call with a short interaction context:

```python
return self.client.retain(bank_id=bank_id, content=content, timestamp=timestamp, document_id=document_id, context="PACTLINE client interaction")
```

Recall powers the Memory Explorer query and the agent question endpoint. PACTLINE asks Hindsight for relevant source facts, stores the result as an operation record, and passes serialized retrieved evidence alongside the client’s SQL commitments to Groq. A simplified view of the answer path is:

```python
recalled=hindsight.recall(bank_id(c),payload.question); evidence=json.dumps(model_dict(recalled),ensure_ascii=False)
answer=groq.answer(payload.question,evidence,cm)
```

Reflect is also wired to a backend endpoint, which stores the returned conclusion separately from recall evidence. The agent question flow calls recall, not reflect, and the frontend Memory Explorer exposes recall only. Reflect is available for explicit API use, not yet an automatic reasoning step in an answer.

## Northstar Logistics: five dated interactions, three records

The seed script defines a concrete example rather than relying on a generated story. Northstar Logistics is a logistics client managed by Aisha Rahman. Its stated preference is weekly progress updates and a monthly executive review. The five interactions run chronologically from November 3 to November 18, 2026:

1. On November 3, Northstar says delivery tracking is still updated manually and asks for an API integration before the next quarterly review.
2. On November 6, PACTLINE’s account manager commits to a working pilot by November 20.
3. On November 10, Northstar’s security team requires data-handling and API-security documentation before approving the integration.
4. On November 14, integration work is progressing, but security approval remains pending.
5. On November 18, Northstar says the documents still have not arrived, so its security team cannot approve the integration.

The seed creates three structured commitments in SQLite: “API integration pilot” (High, Blocked, due November 20, assigned to the Pactline account manager); “Security documentation” (High, Pending, assigned to the Pactline technical lead); and “Quarterly review preparation” (High, At Risk, assigned to the Pactline account team and dependent on the pilot). The seed code explicitly sets these values. They are not evidence that Groq extracted those exact statuses or owners from a live conversation. It also retains the five chronological interaction texts into the Northstar Hindsight bank, recording the result of each operation.


## What changes when earlier context is available

With this example in memory, a question about what delayed the integration can be answered with a sequence: the pilot deadline was agreed; security documentation was required before approval; approval remained pending; and, by November 18, Northstar still had not received the documents. The structured commitment list adds the current application statuses. That is more useful than treating the last message as the whole relationship.

Memory does not guarantee a correct answer. It lets the application retrieve earlier evidence and present it with operational state, instead of reconstructing a relationship from the current turn alone. The UI exposes operation status, so users can distinguish a completed recall from a failed one.

![PACTLINE AI Agent mode](screenshots/agent-mode.png)

*Agent mode is wired to retrieve client context from Hindsight and combine it with the commitment records before asking Groq for an answer. The screenshot reflects a live local request; the seeded Northstar fixture contains five historical interactions.*

## Engineering lessons and limits

**Keep the source of truth explicit.** Semantic memory is not the authoritative status of a deliverable. SQL suits fields users inspect, filter and update.

**Save evidence and failures.** Memory-operation rows store type, bank ID, query or interaction, result and error. Failed retain and recall calls remain visible. The agent can still answer when recall fails, but labels evidence unavailable.

**Make memory boundaries deterministic.** A tenant and client ID produce a stable bank, and routes filter through the configured demo tenant. This is not complete authentication and authorization for multiple real workspaces.

**Be honest about the seed and model path.** Northstar is curated fixture data: the seed creates commitments directly, while ordinary interactions ask Groq to extract them. Without a Groq key, extraction fields are empty; successful Hindsight retention does not prove extraction worked.

**Treat the workflow as a starting point.** Calls are synchronous, so external service availability affects processing and recall. Retain failures mark processing failed, SQLite needs persistent deployment storage, the tenant is fixed, and reflect is not part of the answer flow. No benchmarks establish retrieval quality or business impact.

That is the system I built: explicit commitment tracking alongside contextual memory for questions that span conversations. Its value depends on testing it against real interactions.
