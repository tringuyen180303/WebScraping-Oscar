CREATE TABLE IF NOT EXISTS policies (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  title           TEXT    NOT NULL,
  pdf_url         TEXT    NOT NULL UNIQUE,
  source_page_url TEXT    NOT NULL,
  discovered_at   TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS downloads (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  policy_id       INTEGER NOT NULL REFERENCES policies(id),
  stored_location TEXT,
  downloaded_at   TEXT    NOT NULL DEFAULT (datetime('now')),
  http_status     INTEGER,
  error           TEXT
);

CREATE TABLE IF NOT EXISTS structured_policies (
  id               INTEGER PRIMARY KEY AUTOINCREMENT,
  policy_id        INTEGER NOT NULL REFERENCES policies(id),
  extracted_text   TEXT,
  structured_json  TEXT,
  structured_at    TEXT    NOT NULL DEFAULT (datetime('now')),
  llm_metadata     TEXT,
  validation_error TEXT
);
