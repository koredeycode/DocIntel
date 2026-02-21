# DocIntel

DocIntel is a robust Document Intelligence Pipeline that processes, extracts text from, and analyzes PDF and TXT documents utilizing OpenAI's GPT-4 advanced structured outputs.

## Setup & Run Instructions

### Prerequisites
- Python 3.12+
- Make (optional, but recommended for commands)
- An OpenAI API Key

### Installation

1. Clone the repository and navigate into the `DocIntel` directory.
2. Initialize the environment and install dependencies:
   ```bash
   make install
   ```
   *(Alternatively: `python -m venv venv && source venv/bin/activate && pip install -r requirements.txt`)*

3. Configure Environment Variables:
   Copy `.env.example` to `.env` and fill in your details.
   ```bash
   cp .env.example .env
   ```
   **Crucial:** Ensure you enter your `OPENAI_API_KEY`. The default admin credentials (`admin` / `secret`) are pre-configured.

### Running the Application

Start the backend server:
```bash
make run
```
The server will start at `http://localhost:8000`.

### Using the App
Open `http://localhost:8000/` in your browser. 
1. Log in using `admin` / `secret`.
2. Drag and drop `.txt` or `.pdf` files to upload them.
3. Watch the real-time processing status update dynamically. 
4. Once completed, select a document to view its AI-generated executive summary, sentiment analysis, action items, and raw extracted text.

---

## Architecture Overview

```mermaid
graph LR
    classDef client fill:#f9f9f9,stroke:#333,stroke-width:2px;
    classDef core fill:#e1f5fe,stroke:#0288d1,stroke-width:2px;
    classDef storage fill:#fff3e0,stroke:#f57c00,stroke-width:2px;
    classDef external fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px;

    Client(["Client Browser"]):::client
    
    subgraph "Application Core"
        API["FastAPI Router"]:::core
        Queue["asyncio.Queue"]:::core
        Worker["Background Worker"]:::core
        SSE["SSE Broadcaster"]:::core
    end
    
    subgraph "Storage Layer"
        DB[("SQLite Database")]:::storage
        Disk[("Local Disk")]:::storage
    end
    
    OpenAI["OpenAI (GPT-4)"]:::external
    
    %% Invisible styling links to force OpenAI away from the Storage Layer
    DB ~~~ OpenAI
    Disk ~~~ OpenAI

    Client -- "1. Upload File" --> API
    API -- "2. Stream Save" --> Disk
    API -- "3. Save Status" --> DB
    API -- "4. Enqueue Task" --> Queue
    API -- "5. Return Doc ID" --> Client
    
    Queue -. "6. Process Next" .-> Worker
    Worker -- "7. Read File" --> Disk
    Worker -- "8. Update DB" --> DB
    Worker -- "9. Analyze Text" --> OpenAI
    OpenAI -- "10. JSON Results" --> Worker
    Worker -- "11. Save Results" --> DB
    
    Worker -- "12. Broadcast Event" --> SSE
    Client -- "Listen /stream" --> SSE
```

The system is built on **FastAPI** leveraging modern Python asynchronous features.

1. **Uploads:** A user uploads a document through the secure `/upload` endpoint. The service validates the file, streams the file save to disk using `aiofiles` to avoid blocking the event loop, creates an initial database record (SQLite), and adds the document ID to an `asyncio.Queue`.
2. **Background Worker:** A dedicated background worker loop reads from the queue asynchronously. It orchestrates the text extraction (handling PDF layout parsing and TXT encoding fallbacks).
3. **AI Analysis:** The worker passes the extracted text to OpenAI's native structured outputs (`beta.chat.completions.parse`) mapped perfectly to a Pydantic `AnalysisResult` model, ensuring JSON schema compliance.
4. **SSE Streaming:** Every time the worker transitions statuses (e.g., `pending` -> `processing` -> `analyzing` -> `completed`), it pushes an event to an in-memory broadcast queue. The `/stream` endpoint listens to this queue and pushes Server-Sent Events (SSE) immediately to the connected client for real-time visual feedback.

---

## Design Decisions

- **Queueing & Processing (In-Memory `asyncio.Queue` over Redis/Celery):**
  Given the scope of the project, introducing external dependencies like Redis and Celery would drastically increase operational complexity. An `asyncio.Queue` paired with a background worker injected into the FastAPI `lifespan` achieves highly concurrent, non-blocking processing entirely within the single Python process space.
  *State Persistence Recovery:* Since the queue is held in memory, the system pull data from the SQLite database on startup for any tasks marked as `pending` or `processing` and re-queues them, ensuring no processing tasks get permanently lost on server restarts.

- **Persistence (SQLite via [`aiosqlite`](https://github.com/omnilib/aiosqlite)):**
  A local SQLite database provides sufficient persistence for tracking document metadata and analysis results. Using `aiosqlite` ensures that database queries are fully non-blocking and awaitable.

- **Streaming ([`sse-starlette`](https://github.com/sysid/sse-starlette) via `asyncio.Queue`):**
  Server-Sent Events (SSE) provide a lighter, unidirectional alternative to WebSockets. Because the client only needs to *listen* for status updates (and not send rapid bidirectional data), SSE was chosen to minimize handshake overhead and cleanly distribute status changes across multiple browser tabs simultaneously.

- **Prompt Truncation & System Injection:**
  The AI integration separates instructions (System Prompt) and data payload (User Prompt). By doing this, malicious or anomalous characters inside uploaded text (like rogue curly braces) don't crash Python's `str.format()` methods. Texts are gracefully truncated at 100,000 characters to avoid hitting token limits.

- **OpenAI Beta Structured Outputs (`client.beta.chat.completions.parse`):**
  I used the `client.beta` namespace rather than the standard `client.chat` because parsing responses directly into Pydantic models via `.parse()` is a newly released capability in the OpenAI Python SDK. This beta feature leverages the new "Structured Outputs" API flag at the protocol level, mathematically guaranteeing that the model returns JSON matching the exact schema of our `AnalysisResult` Pydantic class without requiring manual regex or JSON-repair workarounds.

---

## Time Breakdown (5 Hours)

*   **Setup & Authentication (1.0 hr):** Venv, dependency installation, Pydantic settings config, JWT authentication, Request logging middleware.
*   **Database & Storage (1.0 hr):** SQLite asynchronous schema build, disk I/O handling via `aiofiles`, dynamic `UPLOAD_DIR` creation.
*   **Background Processing Engine (1.25 hrs):** Building the `asyncio` Queue Manager, writing the background worker loops, PDF/TXT extraction mechanics, and ensuring lifespan recovery on server restarts.
*   **OpenAI AI Engineering (0.75 hrs):** Structured JSON prompts, `beta.chat.completions.parse` migrations, retry logic on API failures.
*   **SSE Streaming & Frontend (1.0 hr):** Adding the broadcaster, building the dark-mode aesthetic JavaScript dashboard (`index.html`/`app.js`), tying in dynamic token authentication to frontend pipelines.

---

## Trade-offs & Production Considerations

If taking this project to a true production environment with more time, I would refactor the following:

1. **Distributed Queue System:** The in-memory `asyncio` queue works well for a single instance. In a scaled deployment running multiple containerized pods through a load balancer, I would replace this with **Redis/Celery** to distribute processing tasks evenly across a larger pool of worker nodes without duplicating processing efforts.
2. **Database Migration:** Swap SQLite for **PostgreSQL** to avoid write locks and support complex, high-transaction volume queries securely.
3. **Advanced Chunking Strategy:** Currently, very large documents are aggressively truncated at 100k characters. Rather than truncation, I would implement a more efficient chunking strategy.
4. **Cloud Object Storage:** Instead of saving `.pdf` and `.txt` files to a local `UPLOAD_DIR`, files would be streamed directly to an **Amazon S3** bucket using temporary pre-signed urls to support horizontal container scaling without risking missing volume mounts.
