# """
# PDF Discovery: scrapes Oscar's medical guidelines page and stores every PDF link.
# Idempotent — re-runs skip already-known pdf_urls (UNIQUE constraint).
# """

import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent.parent))
from db.database import get_conn, init_db

SOURCE_URL = "https://www.hioscar.com/clinical-guidelines/medical"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; research-bot/1.0; +https://github.com)"}


def fetch_html(url: str) -> str:
    with httpx.Client(headers=HEADERS, follow_redirects=True, timeout=20) as client:
        resp = client.get(url)
        resp.raise_for_status()
        return resp.text


# def is_relevant_link(href: str) -> bool:
#     href_lower = href.lower()
#     return (
#         ".pdf" in href_lower
#         or "/medical" in href_lower
#         or "/pharmacy" in href_lower
#     )

def is_relevant_link(href: str) -> bool:
    href_lower = href.lower()

    # must be a medical guideline page
    # if "/medical/" not in href_lower:
    #     return False

    # exclude unwanted ones
    if any(x in href_lower for x in ["/soc", "/adopted"]):
        return False

    return (
        ".pdf" in href_lower
        or "/medical" in href_lower
        or "/pharmacy" in href_lower
    )


def extract_links(html: str, source_url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen: set[str] = set()

    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()

        if not is_relevant_link(href):
            continue

        full_url = href if href.startswith("http") else urljoin(source_url, href)

        if full_url in seen:
            continue
        seen.add(full_url)

        title = tag.get_text(" ", strip=True) or full_url

        results.append(
            {
                "title": title,
                "pdf_url": full_url,   # keep the field name for now
                "source_page_url": source_url,
                "discovered_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    return results


def run() -> None:
    init_db()

    print(f"Fetching: {SOURCE_URL}")
    html = fetch_html(SOURCE_URL)

    links = extract_links(html, SOURCE_URL)
    print(f"Found {len(links)} relevant links")

    inserted = skipped = 0
    with get_conn() as conn:
        for row in links:
            try:
                conn.execute(
                    """
                    INSERT INTO policies (title, pdf_url, source_page_url, discovered_at)
                    VALUES (:title, :pdf_url, :source_page_url, :discovered_at)
                    """,
                    row,
                )
                inserted += 1
            except Exception:
                skipped += 1
        conn.commit()

    print(f"Inserted: {inserted}  |  Skipped (already exists): {skipped}")


if __name__ == "__main__":
    run()