## Oscar Medical Guidelines → PDF Scraper + “Initial Criteria” Tree Explorer (1 hour + 30 min Q/A)

### Goal
Build a small end-to-end system that:

- Discovers and downloads **all Medical guideline PDFs** linked from Oscar’s medical clinical guidelines page.
- Uses an LLM to structure **exactly ONE** policy’s **initial** medical necessity criteria into a JSON decision tree like `oscar.json`.
- Persists both the scraped policy metadata and the structured tree in a database.
- Provides a UI to browse policies and clearly navigate/render the criteria tree.

Source page: [Oscar Clinical Guidelines: Medical](https://www.hioscar.com/clinical-guidelines/medical)

Example “multiple trees / initial vs continuation” policy page: [`https://www.hioscar.com/medical/cg013v11`](https://www.hioscar.com/medical/cg013v11)

Timebox: **60 minutes implementation + 30 minutes Q/A**.

---

### What you are building (high level)
Your solution must include the following components (implementation details are up to you):

- **PDF discovery**: identify every medical guideline PDF link from the source page.
- **PDF download**: download each discovered PDF and record success/failure.
- **Structuring pipeline (ONE policy only)**: pick one policy PDF, extract text, use an LLM to produce a structured criteria tree, validate it, and store it.
- **UI**: list policies and render the structured criteria tree clearly.

---

### Data model requirements (minimum)
You must store at least:

- **Policies / guidelines (ALL PDFs discovered)**
  - `title` (best-effort from link text / page)
  - `pdf_url`
  - `source_page_url` (the page where the PDF was found)
  - `discovered_at`
  - Uniqueness: `pdf_url` must be unique (reruns must be idempotent)

- **Downloads (ALL PDFs)**
  - `policy_id` (or equivalent link to the policy record)
  - `stored_location` (file path or blob reference)
  - `downloaded_at`
  - `http_status` (or equivalent)
  - `error` (nullable; store failure reason)

- **Structured policy (EXACTLY ONE)**
  - `policy_id` (the one you chose)
  - `extracted_text` (or a reference to stored extracted text)
  - `structured_json` (the criteria tree)
  - `structured_at`
  - `llm_metadata` (model name and/or prompt; minimal is fine)
  - `validation_error` (nullable; store schema validation failures)

---

### Structured JSON format (required)
Your structured output must match the shape of `oscar.json` in this repo.

At minimum:

- Top level:
  - `title` (string)
  - `insurance_name` (string; set to `Oscar Health`)
  - `rules` (object; root node)

- `rules` node shape (recursive):
  - `rule_id` (string)
  - `rule_text` (string)
  - optional `operator` (string; `AND` or `OR`)
  - optional `rules` (array of child nodes)

Notes:

- Leaf nodes have `rule_id` + `rule_text`.
- Non-leaf nodes should include an `operator` and a `rules` array.

---

### Critical constraint: “initial only”
Some policies include:

- Separate **Initial** and **Continuation** criteria, and/or
- Multiple distinct criteria trees (e.g., multiple indications or pathways)

You must structure and store **only ONE tree** and it must represent the **initial** criteria.

You must:

- Implement a reasonable selection method (heuristics are allowed).
- Document your approach in your README section “Initial-only selection logic”.

If you can’t reliably detect “initial”, you may fallback to a deterministic heuristic (example: “first complete criteria tree”), but you must clearly explain it.

---

### Functional requirements (acceptance criteria)

#### A) PDF discovery (ALL)
- From the source page, discover **every** PDF link for medical guidelines.
- Store each in the DB with required metadata.
- Reruns must not duplicate existing records.

#### B) PDF download (ALL)
- Download every discovered PDF.
- Persist download outcomes (success/failure) and where the PDF is stored.
- Must include basic retry + rate limiting (lightweight is fine).

#### C) Structuring pipeline (ONLY ONE policy)
- Choose one discovered policy and structure it.
- Extract text from the PDF and feed it to an LLM.
- Validate the LLM output against the required schema.
- Store:
  - extracted text (or reference)
  - validated structured JSON
  - LLM metadata (minimum: model identifier)

#### D) UI (policy navigation + tree rendering)
- Show a list of discovered policies (at least title + PDF link).
- Indicate whether a policy has a structured tree.
- Provide a detail view for the structured policy that:
  - shows policy title + links (source and/or PDF)
  - renders the criteria as a navigable tree
  - supports expand/collapse per node (minimum)
  - clearly distinguishes operator nodes (`AND` / `OR`) from leaf criteria

---

### Non-functional requirements
- **Polite scraping**: include throttling and retries; avoid hammering the site.
- **Deterministic reruns**: discovery and download steps should be safe to re-run.
- **Error visibility**: failures should be visible in logs and persisted where relevant.

---

### Deliverables
At the end of 60 minutes, the reviewer should be able to:

- Confirm the DB contains **all** discovered PDF records from the source page.
- Confirm PDFs were downloaded (or see recorded failure reasons).
- View **one** structured JSON tree stored in the DB, matching `oscar.json` shape.
- Open the UI and browse policies, and view the structured tree clearly.

Your repo must include:

- This README updated with:
  - Setup instructions (prereqs)
  - How to run: discovery, download, structuring, UI
  - Which policy you structured
  - “Initial-only selection logic” explanation
- An example environment file (e.g., `.env.example`) containing placeholders for any secrets (no real keys committed).

---

### What we’ll cover in the 30-minute Q/A
- How you ensured PDF discovery completeness on the source page.
- How you handled retries, throttling, and idempotency.
- Your “initial-only” selection logic and its failure modes.
- How you validated LLM output and handled malformed JSON.
- Your UI approach to rendering large nested criteria trees.

---

## Setup & How to Run

### Prerequisites

| Tool | Version | Install |
|---|---|---|
| Python | 3.11+ | [python.org](https://python.org) |
| Node.js | 18+ | [nodejs.org](https://nodejs.org) |
| Ollama (optional) | latest | [ollama.com](https://ollama.com) |
| Playwright Chromium | auto | see step 3 |

---

### 1. Clone and create virtual environment

```bash
git clone <repo-url>
cd full-stack-new

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 2. Install Python dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 3. Install Playwright browser (needed for PDF discovery)

```bash
playwright install chromium
```

### 4. Configure environment

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```
# Use OpenAI
OPENAI_API_KEY=sk-...
USE_OLLAMA=false

# OR use local Ollama (no API key needed)
USE_OLLAMA=true
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=llama3.2
```

If using Ollama, pull the model first:

```bash
ollama pull llama3.2
ollama serve          # keep running in a separate terminal
```

---

### 5. Initialize the database

```bash
cd backend
python -c “from db.database import init_db; init_db(); print(‘DB ready’)”
```

This creates `backend/oscar.db` with the three tables: `policies`, `downloads`, `structured_policies`.

---

### 6. Discover all policy links

```bash
python scripts/discover.py
```

Renders the Oscar medical guidelines page with a headless browser, collects every policy page URL, and stores them in the `policies` table. Re-runs are safe — duplicates are skipped.

Expected output:
```
Fetching (headless browser): https://www.hioscar.com/clinical-guidelines/medical
Found 196 policy links
Inserted: 196  |  Skipped (already exists): 0
```

---

### 7. Download all PDFs

```bash
python scripts/download.py
```

Downloads every policy PDF to `downloads/`. Each attempt (success or failure) is recorded in the `downloads` table. Includes 3-attempt retry with exponential backoff and a 1-second delay between requests.

Expected output:
```
Downloading 196 policies...
  [OK]   1: Acupuncture (CG013)
  [OK]   2: Bariatric Surgery (CG002)
  ...
Done.
```

---

### 8. Structure one policy with LLM

```bash
python scripts/structure.py
```

Picks the first successfully downloaded policy not yet structured, extracts its text with `pdfplumber`, sends the initial criteria section to the LLM, validates the JSON output, and saves it to `structured_policies`.

To structure a specific policy by DB id:
```bash
python scripts/structure.py --id 1
```

**Policy structured:** Acupuncture — `CG013` (`downloads/cg013v11.pdf`)

---

### 9. Start the API

```bash
cd backend
uvicorn main:app --reload --port 8000
```

API available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

Key endpoints:
- `GET /policies/` — all discovered policies with download status
- `GET /policies/{id}` — single policy detail
- `GET /structured/` — list of structured policies
- `GET /structured/{policy_id}` — structured JSON tree for a policy

---

### 10. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

---

### Initial-only selection logic

`scripts/structure.py → find_initial_section()`

The extracted PDF text is split on common section headings using this regex:

```
\n(?=(?:Initial|Continued|Background|References|Definitions|Coding)\b)
```

The function then scans each resulting block and returns the first whose heading line contains **”initial”** and does **not** contain **”continuation”**.

**Fallback:** If no block matches (e.g. the policy has no explicit “Initial” heading), the first 4,000 characters of the document are used. This deterministically covers most criteria blocks since Oscar guidelines place criteria near the top.

**Failure modes:**
- Policies that label their initial section differently (e.g. “Criteria for Approval”) will fall back to the first 4,000 chars — still correct in most cases.
- Policies with only one combined criteria block (no initial/continuation split) are handled correctly by the fallback.

---

### Project structure

```
full-stack-new/
├── backend/
│   ├── db/
│   │   ├── schema.sql        # 3 tables: policies, downloads, structured_policies
│   │   └── database.py       # SQLite connection + init_db()
│   ├── scripts/
│   │   ├── discover.py       # Playwright scraper → policies table
│   │   ├── download.py       # PDF downloader → downloads table
│   │   └── structure.py      # LLM pipeline → structured_policies table
│   ├── routes/
│   │   ├── policies.py       # GET /policies/
│   │   └── structured.py     # GET /structured/
│   ├── main.py               # FastAPI app
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx           # Sidebar + detail layout
│   │   ├── components/
│   │   │   ├── PolicyList.jsx    # Scrollable policy list with status dots
│   │   │   └── CriteriaTree.jsx  # Recursive expand/collapse tree
│   │   └── main.jsx
│   └── package.json
├── downloads/                # PDFs stored here
├── oscar.json                # Example structured output shape
├── .env                      # Secrets (not committed)
├── .env.example              # Placeholder env file
└── README.md
```


