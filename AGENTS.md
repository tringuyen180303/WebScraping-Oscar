# Oscar Medical Guidelines PDF Scraper + Initial Criteria Tree Explorer

## Objective
Build a small end-to-end system that:

1. Discovers and downloads **all medical guideline PDFs** linked from Oscar’s medical clinical guidelines page.
2. Selects **exactly one** policy PDF and structures **only its initial medical necessity criteria** into a recursive JSON decision tree.
3. Persists policy metadata, download results, extracted text, and structured JSON in a relational database.
4. Provides a UI to browse policies and render the structured criteria tree with expand/collapse navigation.

Source page:
https://www.hioscar.com/clinical-guidelines/medical

Example policy page with initial vs continuation criteria:
https://www.hioscar.com/medical/cg013v11

---

## Core Constraints
- Discover **every** PDF link from the source page.
- Download **all** discovered PDFs.
- Structure **only one** policy.
- The structured output must represent **initial criteria only**.
- The JSON must match the required recursive schema.
- Reruns must be **idempotent**.
- Use polite scraping: throttling, timeouts, and retries.
- Persist failures clearly.

---

## Recommended Stack
Use a simple, fast-to-implement stack:

- **Backend:** Python + FastAPI
- **Scraping:** requests + BeautifulSoup
- **PDF extraction:** PyMuPDF or pdfplumber
- **Database:** SQLite for speed, Postgres if already available
- **ORM:** SQLAlchemy
- **Validation:** Pydantic
- **UI:** React or server-rendered pages
- **LLM:** any available chat model for JSON structuring

---

## Deliverables
The repository must include:

- Working discovery, download, and structuring pipeline
- UI for policy list and structured tree
- README with:
  - setup instructions
  - how to run each step
  - selected policy
  - initial-only selection logic
- `.env.example` with placeholders for secrets

---

## Data Model

### policies
Store one row per discovered PDF.

Required fields:
- `id`
- `title`
- `pdf_url` (unique)
- `source_page_url`
- `discovered_at`

### downloads
Store one row per download attempt or final download state.

Required fields:
- `id`
- `policy_id`
- `stored_location`
- `downloaded_at`
- `http_status`
- `error` nullable

### structured_policies
Store exactly one structured policy.

Required fields:
- `id`
- `policy_id`
- `extracted_text` or reference
- `structured_json`
- `structured_at`
- `llm_metadata`
- `validation_error` nullable

---

## Structured JSON Schema
The structured output must follow this shape:

```json
{
  "title": "string",
  "insurance_name": "Oscar Health",
  "rules": {
    "rule_id": "string",
    "rule_text": "string",
    "operator": "AND | OR",
    "rules": [
      {
        "rule_id": "string",
        "rule_text": "string"
      }
    ]
  }
}