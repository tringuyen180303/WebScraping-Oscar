"""
Structuring pipeline (ONE policy): extract PDF text → LLM → validate → store.

Initial-only selection logic:
  The extracted text is split on common section headers. We look for a block
  whose heading contains 'initial' (case-insensitive) and does NOT contain
  'continuation'. If no explicit 'initial' section is found we fall back to
  the first complete criteria block in the document.
"""

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import os
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

import pdfplumber
from openai import OpenAI

# Set USE_OLLAMA=true in .env to use local Ollama instead of OpenAI
USE_OLLAMA = os.getenv("USE_OLLAMA", "false").lower() == "true"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.database import get_conn, init_db

DOWNLOADS_DIR = Path(__file__).parent.parent.parent / "downloads"

SYSTEM_PROMPT = """You are a medical policy analyst. Extract the INITIAL medical necessity criteria from the PDF text and return ONLY a JSON object — no explanation, no markdown, no code fences.

The JSON must follow this exact structure:

{
  "title": "Policy title here",
  "insurance_name": "Oscar Health",
  "rules": {
    "rule_id": "1",
    "rule_text": "All of the following criteria must be met",
    "operator": "AND",
    "rules": [
      {
        "rule_id": "1.1",
        "rule_text": "Patient is 18 years or older"
      },
      {
        "rule_id": "1.2",
        "rule_text": "One of the following conditions is present",
        "operator": "OR",
        "rules": [
          { "rule_id": "1.2.1", "rule_text": "Condition A" },
          { "rule_id": "1.2.2", "rule_text": "Condition B" }
        ]
      }
    ]
  }
}

Rules you must follow:
- Output ONLY the raw JSON — no markdown fences, no extra text before or after.
- "rules" at the top level is a single object (NOT an array).
- Every node must have "rule_id" (dotted string) and "rule_text" (string).
- Non-leaf nodes also have "operator" ("AND" or "OR") and "rules" (array of child nodes).
- Leaf nodes have only "rule_id" and "rule_text" — no operator, no rules array.
- Extract ONLY the initial criteria. Ignore continuation criteria."""


def extract_text(pdf_path: Path) -> str:
    parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                parts.append(text)
    return "\n".join(parts)


def find_initial_section(text: str) -> str:
    """Return the portion of text most likely to be the initial criteria."""
    sections = re.split(
        r"\n(?=(?:Initial|Continued|Background|References|Definitions|Coding)\b)",
        text,
        flags=re.IGNORECASE,
    )
    for section in sections:
        heading = section.split("\n", 1)[0].lower()
        if "initial" in heading and "continuation" not in heading:
            return section

    # fallback: return first 4000 chars (covers most criteria blocks)
    return text[:4000]


def validate_tree(obj: dict) -> str | None:
    """Return an error string if the object doesn't match required shape, else None."""
    if not isinstance(obj.get("title"), str):
        return "missing or invalid 'title'"
    if not isinstance(obj.get("insurance_name"), str):
        return "missing or invalid 'insurance_name'"
    rules = obj.get("rules")
    if not isinstance(rules, dict):
        return "missing or invalid 'rules' (must be object)"
    if "rule_id" not in rules or "rule_text" not in rules:
        return "root rules node missing rule_id or rule_text"
    return None


def get_client() -> tuple[OpenAI, str]:
    if USE_OLLAMA:
        client = OpenAI(base_url=OLLAMA_BASE_URL, api_key="ollama")
        return client, OLLAMA_MODEL
    return OpenAI(), "gpt-4o-mini"


def call_llm(client: OpenAI, text: str, policy_title: str, model: str) -> tuple[dict | None, str, str | None]:
    user_msg = f"Policy: {policy_title}\n\nExtracted text:\n{text[:6000]}"

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        temperature=0,
    )
    raw = response.choices[0].message.content.strip()
    llm_meta = json.dumps({"model": model, "provider": "ollama" if USE_OLLAMA else "openai"})

    print(f"\n--- Raw LLM output ---\n{raw[:1000]}\n---")

    # Strip markdown fences if Ollama wraps the JSON
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw).strip()

    try:
        parsed = json.loads(raw)
        return parsed, llm_meta, None
    except json.JSONDecodeError as exc:
        return None, llm_meta, f"JSON parse error: {exc}"


def run(policy_id: int | None = None) -> None:
    init_db()

    with get_conn() as conn:
        if policy_id:
            policy = conn.execute(
                "SELECT p.*, d.stored_location FROM policies p "
                "JOIN downloads d ON d.policy_id = p.id "
                "WHERE p.id = ? AND d.stored_location IS NOT NULL LIMIT 1",
                (policy_id,),
            ).fetchone()
        else:
            # pick first successfully downloaded policy not yet structured
            policy = conn.execute(
                """
                SELECT p.*, d.stored_location FROM policies p
                JOIN downloads d ON d.policy_id = p.id
                WHERE d.stored_location IS NOT NULL
                  AND p.id NOT IN (SELECT policy_id FROM structured_policies)
                LIMIT 1
                """
            ).fetchone()

    if not policy:
        print("No eligible policy found. Run download.py first.")
        return

    print(f"Structuring policy #{policy['id']}: {policy['title']}")

    pdf_path = Path(policy["stored_location"])
    full_text = extract_text(pdf_path)
    initial_text = find_initial_section(full_text)

    client, model = get_client()
    print(f"  Using model: {model} ({'Ollama' if USE_OLLAMA else 'OpenAI'})")
    structured, llm_meta, parse_error = call_llm(client, initial_text, policy["title"], model)

    validation_error = None
    structured_json = None
    if parse_error:
        validation_error = parse_error
        print(f"  LLM parse error: {parse_error}")
    else:
        validation_error = validate_tree(structured)
        if validation_error:
            print(f"  Validation error: {validation_error}")
        else:
            structured_json = json.dumps(structured, indent=2)
            print("  Structured successfully.")

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO structured_policies
                (policy_id, extracted_text, structured_json, structured_at, llm_metadata, validation_error)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                policy["id"],
                full_text,
                structured_json,
                datetime.now(timezone.utc).isoformat(),
                llm_meta,
                validation_error,
            ),
        )
        conn.commit()

    print("Saved to structured_policies.")


if __name__ == "__main__":
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else None
    run(pid)
