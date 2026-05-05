from fastapi import APIRouter, HTTPException
from db.database import get_conn

router = APIRouter(prefix="/policies", tags=["policies"])


@router.get("/")
def list_policies():
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                p.id, p.title, p.pdf_url, p.source_page_url, p.discovered_at,
                d.stored_location, d.http_status, d.error, d.downloaded_at,
                CASE WHEN sp.id IS NOT NULL THEN 1 ELSE 0 END AS has_structured
            FROM policies p
            LEFT JOIN downloads d ON d.policy_id = p.id
            LEFT JOIN structured_policies sp ON sp.policy_id = p.id
            ORDER BY p.id
            """
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{policy_id}")
def get_policy(policy_id: int):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                p.id, p.title, p.pdf_url, p.source_page_url, p.discovered_at,
                d.stored_location, d.http_status, d.error, d.downloaded_at,
                CASE WHEN sp.id IS NOT NULL THEN 1 ELSE 0 END AS has_structured
            FROM policies p
            LEFT JOIN downloads d ON d.policy_id = p.id
            LEFT JOIN structured_policies sp ON sp.policy_id = p.id
            WHERE p.id = ?
            """,
            (policy_id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Policy not found")
    return dict(row)
