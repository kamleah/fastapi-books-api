# Architecture

This document explains **how the system fits together** and **how data flows** through it. Every diagram is [Mermaid](https://mermaid.js.org/) and renders on GitHub.

- [1. System overview](#1-system-overview)
- [2. Backend layers](#2-backend-layers)
- [3. Data model](#3-data-model)
- [4. Flow: create a book (transactional outbox)](#4-flow-create-a-book-transactional-outbox)
- [5. Flow: login and the frontend proxy](#5-flow-login-and-the-frontend-proxy)
- [6. Flow: ask your library (RAG)](#6-flow-ask-your-library-rag)
- [7. Flow: Book Agent chat (LangGraph + MCP + SSE)](#7-flow-book-agent-chat-langgraph--mcp--sse)
- [8. Flow: report job (RabbitMQ)](#8-flow-report-job-rabbitmq)
- [9. Flow: notification (Kafka)](#9-flow-notification-kafka)
- [10. Container start-up order](#10-container-start-up-order)
- [11. Design decisions](#11-design-decisions)

---

## 1. System overview

```mermaid
flowchart TB
    user([User / Browser])

    subgraph FE["books-chat-ui  -  Next.js :3000"]
        pages["Pages and components"]
        proxy["Server routes<br/>/api/backend/* proxy<br/>/api/auth/* login cookie<br/>/api/agents/... SSE proxy"]
    end

    subgraph BE["api  -  FastAPI :8000"]
        rest["REST routers<br/>books, authors, search,<br/>reports, users"]
        genai["GenAI routers<br/>/genai, /llm"]
        agent["Book Agent<br/>(LangGraph ReAct)"]
        mcp["MCP server<br/>/mcp (JWT protected)"]
    end

    subgraph DATA["Data stores"]
        pg[("PostgreSQL<br/>books, authors, outbox,<br/>conversations, checkpoints")]
        es[("Elasticsearch<br/>books + books_semantic")]
        shards[("Learning DBs<br/>3 tenant shards, shared DB,<br/>3 user shards")]
    end

    subgraph WORKERS["Background workers"]
        outbox["outbox-worker"]
        report["report-worker"]
        email["email-worker"]
    end

    subgraph BROKERS["Message brokers"]
        rmq{{"RabbitMQ<br/>book-report-jobs"}}
        kafka{{"Kafka<br/>notification-events"}}
    end

    gemini(["Google Gemini API"])

    user --> pages
    pages --> proxy
    proxy -->|"HTTP + Bearer JWT"| rest
    proxy --> genai
    proxy -->|"stream"| agent

    rest --> pg
    rest --> es
    rest --> shards
    genai --> es
    genai --> gemini
    agent --> gemini
    agent -->|"tool calls"| mcp
    mcp --> pg

    pg -. "outbox_events" .-> outbox
    outbox --> es
    outbox --> gemini

    rest -->|"publish job"| rmq --> report --> pg
    rest -->|"publish event"| kafka --> email
```

**Key ideas**

| Idea | Where it shows up |
|---|---|
| The browser never talks to FastAPI directly | The Next.js server proxies every call, so there is no CORS and the JWT stays in an HTTP-only cookie. |
| PostgreSQL is the source of truth | Elasticsearch only stores searchable copies, kept in sync by the outbox worker. |
| Slow work happens in the background | CSV reports (RabbitMQ), emails (Kafka) and search indexing (outbox) never block an HTTP request. |
| The AI agent has only the user's permissions | It calls MCP tools with the caller's own JWT. |

## 2. Backend layers

Each feature follows the same path. Each layer has **one job** and only talks to the layer below it.

```mermaid
flowchart LR
    http([HTTP request]) --> router
    subgraph app["app/"]
        router["routers/<br/>URL, validation, HTTP errors"]
        schema["schemas/<br/>Pydantic input and output shapes"]
        service["services/<br/>business rules, transactions"]
        repo["repositories/<br/>SQL only"]
        model["models/<br/>SQLAlchemy tables"]
    end
    router -. "validates with" .-> schema
    router --> service --> repo --> model --> db[("PostgreSQL")]
```

| Layer | Allowed to | Must not |
|---|---|---|
| Router | parse input, call one service, map `ValueError` to HTTP status | contain business rules or SQL |
| Service | enforce rules, `commit()` / `rollback()`, write outbox events | know about HTTP |
| Repository | build queries, `flush()` | commit, raise HTTP errors |
| Model | describe tables and relationships | contain logic |

## 3. Data model

```mermaid
erDiagram
    AUTHORS ||--o{ BOOKS : writes
    AUTHORS {
        int id PK
        string name
        string email UK
    }
    BOOKS {
        int id PK
        string title
        string isbn UK
        decimal price
        int author_id FK
        text description
    }
    OUTBOX_EVENTS {
        int id PK
        string event_type
        int aggregate_id
        json payload
        int attempts
        text last_error
        datetime processed_at
        datetime next_retry_at
        datetime dead_lettered_at
    }
    CONVERSATIONS {
        uuid id PK
        uuid user_id
        string title
        bool is_archived
        datetime updated_at
    }
    REPORT_JOBS {
        string id PK
        string report_type
        string status
        string report_path
        text error_message
    }
```

`OUTBOX_EVENTS.aggregate_id` points at a book id by convention (no foreign key, so events survive a book deletion). `CONVERSATIONS.user_id` refers to a user stored in the **sharded user databases**, which is why it is not a foreign key either. Chat messages live in LangGraph's own checkpoint tables.

## 4. Flow: create a book (transactional outbox)

Problem: the book must be saved in PostgreSQL **and** become searchable in Elasticsearch. If we called both directly and one failed, they would disagree. The outbox pattern makes the database transaction the single point of truth.

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant R as books router
    participant S as book service
    participant DB as PostgreSQL
    participant W as outbox-worker
    participant G as Gemini
    participant ES as Elasticsearch
    participant K as Kafka

    C->>R: POST /api/v1/books
    R->>S: create_book(data)
    S->>DB: author exists? ISBN unique?
    rect rgb(235, 245, 255)
    Note over S,DB: ONE transaction
    S->>DB: INSERT book
    S->>DB: INSERT outbox_event (book_created)
    S->>DB: COMMIT
    end
    S-->>K: EmailNotification (best effort)
    S-->>R: book
    R-->>C: 201 Created

    loop every 5 s
        W->>DB: unprocessed, due events
        W->>ES: index in "books" (keyword)
        W->>G: embed title + author + description
        W->>ES: index in "books_semantic" (vector)
        W->>DB: processed_at = now
    end
```

Failure handling in the worker: on error `attempts` increases and `next_retry_at` is set with exponential back-off (5, 10, 20, 40 s, capped at 120 s). After 5 failures the event is **dead-lettered** and shown in the UI under *Operations*, where an admin can retry it.

```mermaid
stateDiagram-v2
    [*] --> Pending: event inserted
    Pending --> Processed: worker succeeds
    Pending --> Retrying: worker fails (attempts < 5)
    Retrying --> Processed: retry succeeds
    Retrying --> Retrying: fails again (back-off grows)
    Retrying --> DeadLetter: 5th failure
    DeadLetter --> Pending: admin retry
    Processed --> [*]
```

## 5. Flow: login and the frontend proxy

```mermaid
sequenceDiagram
    autonumber
    actor U as Browser
    participant N as Next.js server routes
    participant A as FastAPI
    participant UDB as User shard (by email)

    U->>N: POST /api/auth/login {email, password}
    N->>A: POST /api/users/login
    A->>UDB: find user, verify Argon2 hash
    A-->>N: {access_token (JWT)}
    N-->>U: Set-Cookie books_mcp_access_token (HttpOnly) + {authenticated: true}

    Note over U,N: JavaScript can never read the token

    U->>N: GET /api/backend/api/v1/books
    N->>N: read cookie, add Authorization: Bearer token
    N->>A: GET /api/v1/books
    A-->>N: JSON
    N-->>U: JSON
```

A user's shard is chosen from their e-mail address, so a login touches exactly one of three user databases.

## 6. Flow: ask your library (RAG)

RAG = **R**etrieval-**A**ugmented **G**eneration. The model answers from real catalogue entries instead of from memory.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant API as POST /genai/rag
    participant G as Gemini
    participant ES as Elasticsearch

    U->>API: "Which books teach Python?"
    API->>G: embed the question
    G-->>API: vector (3072 numbers)
    API->>ES: kNN search in books_semantic (top 5)
    ES-->>API: books with similarity scores
    API->>API: keep scores >= 0.80
    alt nothing relevant
        API-->>U: "I couldn't find relevant books"
    else matches found
        API->>G: prompt = rules + matching books + question
        G-->>API: grounded answer
        API-->>U: answer + source books
    end
```

## 7. Flow: Book Agent chat (LangGraph + MCP + SSE)

```mermaid
sequenceDiagram
    autonumber
    actor U as Browser
    participant N as Next.js route
    participant A as FastAPI agents router
    participant DB as PostgreSQL
    participant AG as LangGraph agent
    participant G as Gemini
    participant M as MCP server (/mcp)

    U->>N: POST /api/agents/book/chat/stream {message}
    N->>A: same call + Bearer JWT from cookie
    A->>A: verify JWT
    A->>DB: create or load conversation (owner check)
    A-->>N: SSE event: conversation
    A->>AG: run(message, thread_id = user:ID:conversation:ID)
    AG->>DB: load earlier messages (checkpointer)
    loop until final answer
        AG->>G: think
        opt model decides to use a tool
            AG->>M: search_books / get_book (with the user's JWT)
            M->>DB: query books
            M-->>AG: result
        end
    end
    AG-->>A: text chunks
    A-->>N: SSE events: token, token, ...
    N-->>U: streamed to the screen
    A-->>N: SSE event: done
    AG->>DB: save checkpoint (memory)
```

SSE event names: `conversation`, `token`, `done`, `error`. If the browser disconnects, the generator is cancelled and cleaned up.

## 8. Flow: report job (RabbitMQ)

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant API as reports router
    participant DB as PostgreSQL
    participant Q as RabbitMQ queue book-report-jobs
    participant W as report-worker
    participant FS as ./reports volume

    C->>API: POST /api/v1/reports/books
    API->>DB: INSERT report_job (queued)
    API->>Q: publish {job_id} (durable)
    API-->>C: 202 Accepted + job id

    Q->>W: deliver message
    W->>DB: status = processing
    W->>DB: read all books
    W->>FS: write books_JOBID.csv
    W->>DB: status = completed + path
    W->>Q: ack

    C->>API: GET /api/v1/reports/JOBID
    API-->>C: status
    C->>API: GET /api/v1/reports/JOBID/download
    API->>FS: read file (path must be inside reports dir)
    API-->>C: CSV
```

If RabbitMQ is unreachable the job is marked `failed` and the API answers `503`.

## 9. Flow: notification (Kafka)

```mermaid
flowchart LR
    create["create_book()<br/>after COMMIT"] --> hook["publish_book_creation_email()"]
    hook -->|"author has an email?"| prod["Kafka producer<br/>(best effort)"]
    prod -->|"topic notification-events"| topic{{"Kafka"}}
    topic --> consumer["email-worker"]
    consumer --> fake["prints a fake email"]
    prod -. "Kafka down: log and continue" .-> hook
```

Notifications never make a request fail: errors are logged and ignored.

## 10. Container start-up order

```mermaid
flowchart TD
    pg[(postgres)] --> init
    sh[(3 shards + shared + 3 user DBs)] --> init
    init["db-init<br/>alembic upgrade head<br/>+ create shard tables"] -->|"exits 0"| api
    es[(elasticsearch)] --> api
    kafka[kafka] --> api
    redis[redis] --> api
    api["api"] -->|"healthy"| ui["books-chat-ui"]
    es --> ow["outbox-worker"]
    pg --> ow
    rmq[rabbitmq] -->|"healthy"| rw["report-worker"]
    kafka --> ew["email-worker"]
```

`docker compose up` starts everything in this order automatically. `db-init` is a **one-shot job**: it runs, creates what is missing and exits.

## 11. Design decisions

| Decision | Why | Trade-off |
|---|---|---|
| Layered architecture | Rules are testable without HTTP or SQL | A little more code per feature |
| Transactional outbox | No lost updates when Elasticsearch is down | Search is *eventually* consistent (seconds) |
| Next.js proxy + HTTP-only cookie | Token cannot be stolen by XSS; no CORS | One extra hop |
| MCP between agent and data | The agent only gets explicit, auditable tools | Slightly more latency than direct DB access |
| Agent tools are read-only | An LLM mistake cannot modify data | Cannot create books by chat |
| Notifications are best effort | A mail outage must not block users | Emails can be lost; use the outbox for guarantees |
| Sharding modules are demos | Show routing by key without complicating the core app | Not used by the books feature |
