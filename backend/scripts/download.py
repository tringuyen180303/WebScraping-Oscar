"""
PDF Download: downloads every policy PDF and records outcome in downloads table.

Behavior:
- Skips already-successful downloads on reruns.
- Treats Oscar guideline pages (like /medical/... or /pharmacy/...) as intermediate pages.
- Uses Playwright to render those pages and find the real PDF URL.
- Prefers the <embed original-url="...pdf"> attribute when present.
- Downloads only bytes that are actually PDFs.
- Stores each attempt in the downloads table.

Install:
  pip install httpx beautifulsoup4 tenacity playwright
  playwright install
"""

from __future__ import annotations

import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from db.database import get_conn, init_db  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Playwright is required for Oscar guideline-page resolution. "
        "Install it with: pip install playwright && playwright install"
    ) from exc


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; research-bot/1.0; +https://github.com)"
}
DOWNLOADS_DIR = Path(__file__).resolve().parent.parent / "downloads"
POLITENESS_DELAY = 1.0


def is_pdf_bytes(content: bytes) -> bool:
    return content.startswith(b"%PDF-")


def safe_filename(policy_id: int, source_url: str, fallback_title: str = "policy") -> str:
    parsed = urlparse(source_url)
    base = Path(parsed.path).name or fallback_title
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("_")
    if not base.lower().endswith(".pdf"):
        base += ".pdf"
    return f"{policy_id:04d}_{base}"


def already_downloaded_successfully(conn, policy_id: int) -> bool:
    row = conn.execute(
        """
        SELECT 1
        FROM downloads
        WHERE policy_id = ?
          AND error IS NULL
          AND stored_location IS NOT NULL
        LIMIT 1
        """,
        (policy_id,),
    ).fetchone()
    return row is not None


def record_download(
    conn,
    policy_id: int,
    stored_location: str | None,
    http_status: int | None,
    error: str | None,
) -> None:
    conn.execute(
        """
        INSERT INTO downloads
            (policy_id, stored_location, downloaded_at, http_status, error)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            policy_id,
            stored_location,
            datetime.now(timezone.utc).isoformat(),
            http_status,
            error,
        ),
    )
    conn.commit()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=8),
    retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
    reraise=True,
)
def fetch(client: httpx.Client, url: str) -> httpx.Response:
    resp = client.get(url, follow_redirects=True, timeout=30)
    resp.raise_for_status()
    return resp


def render_page(url: str) -> tuple[str, str, str | None]:
    """
    Render a page with Playwright.
    Returns (final_url, rendered_html, intercepted_pdf_url).
    intercepted_pdf_url is set if a PDF network request was captured during load.
    """
    intercepted_pdf_url = None

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=HEADERS["User-Agent"])

        def on_request(request):
            nonlocal intercepted_pdf_url
            req_url = request.url
            if intercepted_pdf_url is None and req_url.endswith(".pdf"):
                intercepted_pdf_url = req_url

        page.on("request", on_request)
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(1500)
        html = page.content()
        final_url = page.url
        browser.close()

    return final_url, html, intercepted_pdf_url


def extract_pdf_from_embed_original_url(html: str, base_url: str) -> str | None:
    """
    Oscar often renders PDFs through Chrome's PDF viewer. The actual document URL
    is commonly stored in <embed original-url="...pdf">.
    """
    soup = BeautifulSoup(html, "html.parser")
    for emb in soup.find_all("embed"):
        original_url = emb.get("original-url")
        if original_url and ".pdf" in original_url.lower():
            return original_url if original_url.startswith("http") else urljoin(base_url, original_url)
    return None


def extract_pdf_candidates_from_html(html: str, base_url: str) -> list[str]:
    """
    Pull out any candidate PDF URLs from rendered HTML.
    Looks for:
    - <embed original-url="...pdf">
    - <iframe src="...pdf">
    - <object data="...pdf">
    - normal <a href="...pdf"> links
    - PDF text links
    - regex fallback
    """
    soup = BeautifulSoup(html, "html.parser")
    candidates: list[str] = []
    seen: set[str] = set()

    def add(url: str | None) -> None:
        if not url:
            return
        full_url = url if url.startswith("http") else urljoin(base_url, url)
        if full_url not in seen:
            seen.add(full_url)
            candidates.append(full_url)

    # 1) Chrome PDF viewer embed original-url
    for emb in soup.find_all("embed"):
        add(emb.get("original-url"))
        add(emb.get("src"))

    # 2) iframe/object/embed src/data links
    for tag in soup.find_all(["iframe", "object", "embed"]):
        add(tag.get("src"))
        add(tag.get("data"))

    # 3) normal anchor tags
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        text = a.get_text(" ", strip=True).lower()
        full_url = href if href.startswith("http") else urljoin(base_url, href)

        if ".pdf" in full_url.lower() or text == "pdf" or text.endswith(" pdf"):
            add(full_url)

    # 4) regex fallback for hidden PDF URLs in scripts/text
    if not candidates:
        for match in re.finditer(r'https?://[^"\']+?\.pdf(?:\?[^"\']*)?', html, flags=re.I):
            add(match.group(0))

    return candidates


def resolve_pdf_bytes(
    client: httpx.Client,
    source_url: str,
) -> tuple[str | None, bytes | None, int | None, str | None]:
    """
    Try to resolve a real PDF from a source URL.

    Returns:
      (final_pdf_url, pdf_bytes, http_status, error)
    """
    # 1) Try direct HTTP fetch first
    try:
        resp = fetch(client, source_url)
        ctype = resp.headers.get("content-type", "").lower()

        # Direct PDF response
        if "application/pdf" in ctype or is_pdf_bytes(resp.content):
            return str(resp.url), resp.content, resp.status_code, None

        # If the response is HTML, try to find PDF candidates in it.
        if "text/html" in ctype or resp.text.lstrip().startswith("<"):
            pdf_url = extract_pdf_from_embed_original_url(resp.text, str(resp.url))
            if pdf_url:
                try:
                    pdf_resp = fetch(client, pdf_url)
                    pdf_ctype = pdf_resp.headers.get("content-type", "").lower()
                    if "application/pdf" in pdf_ctype or is_pdf_bytes(pdf_resp.content):
                        return str(pdf_resp.url), pdf_resp.content, pdf_resp.status_code, None
                except Exception:
                    pass

            candidates = extract_pdf_candidates_from_html(resp.text, str(resp.url))
            for candidate_url in candidates:
                try:
                    pdf_resp = fetch(client, candidate_url)
                    pdf_ctype = pdf_resp.headers.get("content-type", "").lower()
                    if "application/pdf" in pdf_ctype or is_pdf_bytes(pdf_resp.content):
                        return str(pdf_resp.url), pdf_resp.content, pdf_resp.status_code, None
                except Exception:
                    continue
    except Exception:
        # We'll fall back to Playwright below.
        pass

    # 2) Render with Playwright — intercept the PDF network request
    try:
        final_url, rendered_html, intercepted_pdf_url = render_page(source_url)

        # Best case: Playwright captured the PDF URL directly from a network request
        if intercepted_pdf_url:
            try:
                pdf_resp = fetch(client, intercepted_pdf_url)
                if "application/pdf" in pdf_resp.headers.get("content-type", "").lower() or is_pdf_bytes(pdf_resp.content):
                    return str(pdf_resp.url), pdf_resp.content, pdf_resp.status_code, None
            except Exception:
                pass

        # Fallback: scan the rendered DOM for PDF links
        candidates = (
            ([extract_pdf_from_embed_original_url(rendered_html, final_url)] if extract_pdf_from_embed_original_url(rendered_html, final_url) else [])
            + extract_pdf_candidates_from_html(rendered_html, final_url)
        )
        for candidate_url in candidates:
            try:
                pdf_resp = fetch(client, candidate_url)
                if "application/pdf" in pdf_resp.headers.get("content-type", "").lower() or is_pdf_bytes(pdf_resp.content):
                    return str(pdf_resp.url), pdf_resp.content, pdf_resp.status_code, None
            except Exception:
                continue

        return None, None, None, "No downloadable PDF found after rendering page"
    except Exception as exc:
        return None, None, None, f"Playwright render failed: {exc}"

def already_downloaded_successfully(conn, policy_id: int) -> bool:
    row = conn.execute(
        """
        SELECT stored_location
        FROM downloads
        WHERE policy_id = ?
          AND error IS NULL
        ORDER BY id DESC
        LIMIT 1
        """,
        (policy_id,),
    ).fetchone()

    if not row:
        return False

    path = row["stored_location"]
    return path and Path(path).exists()

def run(limit: int | None = None) -> None:
    init_db()
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    query = "SELECT id, title, pdf_url FROM policies ORDER BY id"
    if limit:
        query += f" LIMIT {limit}"

    with get_conn() as conn:
        policies = conn.execute(query
        ).fetchall()

    print(f"Downloading {len(policies)} policies...")

    with httpx.Client(headers=HEADERS) as client:
        for policy in policies:
            policy_id = policy["id"]
            title = policy["title"]
            source_url = policy["pdf_url"]

            # Skip if already downloaded successfully
            with get_conn() as conn:
                if already_downloaded_successfully(conn, policy_id):
                    print(f"  [SKIP] {policy_id}: already downloaded successfully")
                    continue

            stored_location = None
            http_status = None
            error = None

            try:
                final_pdf_url, pdf_bytes, http_status, resolve_error = resolve_pdf_bytes(client, source_url)

                if pdf_bytes and final_pdf_url:
                    filename = safe_filename(policy_id, final_pdf_url, title)
                    dest = DOWNLOADS_DIR / filename
                    dest.write_bytes(pdf_bytes)
                    stored_location = str(dest)
                    print(f"  [OK]   {policy_id}: {title[:70]}")
                else:
                    error = resolve_error or "Could not resolve PDF"
                    print(f"  [FAIL] {policy_id}: {title[:70]} — {error}")

            except Exception as exc:
                error = str(exc)
                print(f"  [FAIL] {policy_id}: {title[:70]} — {error}")

            with get_conn() as conn:
                record_download(
                    conn=conn,
                    policy_id=policy_id,
                    stored_location=stored_location,
                    http_status=http_status,
                    error=error,
                )

            time.sleep(POLITENESS_DELAY)

    print("Done.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Max number of policies to download")
    args = parser.parse_args()
    run(limit=args.limit)