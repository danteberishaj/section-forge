-- Section Library (SQLite). Vectors are float32 BLOBs in section_vector; search is brute-force numpy.
-- Paths are relative to the data directory (SF_DATA, default ./data).

CREATE TABLE IF NOT EXISTS source_site (
  id            TEXT PRIMARY KEY,          -- sha1(url|slug)[:12]
  url           TEXT NOT NULL,             -- preview site URL (normalised)
  template      TEXT,                      -- marketplace slug
  template_url  TEXT,
  name          TEXT,
  creator       TEXT,
  category      TEXT,
  price         TEXT,
  lists         TEXT,                      -- JSON: {"best": 3, "trending": 12}  (list → rank, 1-based)
  robots_ok     INTEGER NOT NULL DEFAULT 1,
  captured_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS section (
  id             TEXT PRIMARY KEY,         -- sha1(page_url|selector)[:12]
  source_site_id TEXT NOT NULL REFERENCES source_site(id),
  page_url       TEXT NOT NULL,
  selector       TEXT NOT NULL,
  position       INTEGER,                  -- order on the source page
  archetype      TEXT NOT NULL,
  archetype_by   TEXT,                     -- name | heading | structure | manual
  name           TEXT,                     -- layer name / aria-label
  heading        TEXT,
  width          REAL,
  height         REAL,
  outline        TEXT,                     -- JSON from segment.js
  tags           TEXT,                     -- JSON array: tone, colour, density, media, motion, + agent tags
  capture_depth  TEXT NOT NULL CHECK (capture_depth IN ('shallow','captured','verified')),
  screenshot     TEXT,                     -- shallow screenshot (1440)
  capture_path   TEXT,                     -- deep capture folder
  spec_path      TEXT,
  rubric_score   REAL,                     -- 0–100 from the design-research rubric
  rubric_notes   TEXT,
  content_hash   TEXT,
  captured_at    TEXT NOT NULL,
  verified_at    TEXT,
  UNIQUE (page_url, selector)
);
CREATE INDEX IF NOT EXISTS section_archetype ON section(archetype);
CREATE INDEX IF NOT EXISTS section_source ON section(source_site_id);

CREATE TABLE IF NOT EXISTS section_vector (
  section_id  TEXT NOT NULL REFERENCES section(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL CHECK (kind IN ('visual','structure','content','expressive')),
  vec         BLOB NOT NULL,
  PRIMARY KEY (section_id, kind)
);

CREATE TABLE IF NOT EXISTS project (
  id          TEXT PRIMARY KEY,
  name        TEXT,
  category    TEXT,
  brief_hash  TEXT,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS usage (
  project_id  TEXT NOT NULL REFERENCES project(id),
  section_id  TEXT NOT NULL REFERENCES section(id),
  page        TEXT NOT NULL,
  slot        TEXT NOT NULL,
  operators   TEXT,                       -- JSON array of variation operators
  used_at     TEXT NOT NULL,
  PRIMARY KEY (project_id, section_id, page)
);
CREATE INDEX IF NOT EXISTS usage_section ON usage(section_id, used_at);

CREATE TABLE IF NOT EXISTS site_fingerprint (
  project_id         TEXT PRIMARY KEY REFERENCES project(id),
  archetype_sequence TEXT NOT NULL,       -- JSON: {page: [archetype, …]}
  section_ids        TEXT NOT NULL,       -- JSON array
  source_ids         TEXT NOT NULL,       -- JSON array
  operators          TEXT,                -- JSON array (all operators applied)
  token_profile      TEXT,                -- JSON: type_ratio, spacing_base, radius, color_temp, contrast, motion
  layout_vector      BLOB,                -- mean visual vector of the selected sections
  created_at         TEXT NOT NULL
);
