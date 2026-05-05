import json
from fastapi import APIRouter, HTTPException
from db.database import get_conn

router = APIRouter(prefix="/structured", tags=["structured"])


@router.get("/")
def list_structured():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT sp.id, sp.policy_id, p.title, sp.structured_at,
                   sp.llm_metadata, sp.validation_error,
                   CASE WHEN sp.structured_json IS NOT NULL THEN 1 ELSE 0 END AS has_json
            FROM structured_policies sp
            JOIN policies p ON p.id = sp.policy_id
            ORDER BY sp.id
            """
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{policy_id}")
def get_structured(policy_id: int):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT sp.*, p.title, p.pdf_url
            FROM structured_policies sp
            JOIN policies p ON p.id = sp.policy_id
            WHERE sp.policy_id = ?
            """,
            (policy_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Structured policy not found")
    data = dict(row)
    if data.get("structured_json"):
        data["structured_json"] = json.loads(data["structured_json"])
    if data.get("llm_metadata"):
        data["llm_metadata"] = json.loads(data["llm_metadata"])
    return data
