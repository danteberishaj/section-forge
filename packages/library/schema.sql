-- Section Library metadata (SQLite). Vectors live in LanceDB, keyed by section_id / project_id.

CREATE TABLE source_site (
  id            TEXT PRIMARY KEY,
  url           TEXT NOT NULL UNIQUE,
  template      TEXT,
  creator       TEXT,
  category      TEXT,
  badges        TEXT,            -- JSON: ["featured","top-rated"], rank
  robots_ok     INTEGER NOT NULL DEFAULT 1,
  captured_at   TEXT NOT NULL
);

CREATE TABLE section (
  id             TEXT PRIMARY KEY,
  source_site_id TEXT NOT NULL REFERENCES source_site(id),
  page_url       TEXT NOT NULL,
  selector       TEXT NOT NULL,
  position       INTEGER,        -- order on the source page
  archetype      TEXT NOT NULL,
  tags           TEXT,           -- JSON: mood, density, media, motion_intensity
  capture_depth  TEXT NOT NULL CHECK (capture_depth IN ('shallow','verified')),
  spec_path      TEXT,
  quality        REAL,
  content_hash   TEXT,           -- detect source changes
  captured_at    TEXT NOT NULL,
  verified_at    TEXT
);
CREATE INDEX section_archetype ON section(archetype);

CREATE TABLE project (
  id          TEXT PRIMARY KEY,
  category    TEXT,
  brief_hash  TEXT,
  created_at  TEXT NOT NULL
);

CREATE TABLE usage (
  project_id  TEXT NOT NULL REFERENCES project(id),
  section_id  TEXT NOT NULL REFERENCES section(id),
  page        TEXT NOT NULL,
  slot        TEXT NOT NULL,
  operators   TEXT,             -- JSON array of variation operators
  used_at     TEXT NOT NULL,
  PRIMARY KEY (project_id, section_id, page)
);
CREATE INDEX usage_section ON usage(section_id, used_at);

CREATE TABLE site_fingerprint (
  project_id         TEXT PRIMARY KEY REFERENCES project(id),
  archetype_sequence TEXT NOT NULL,  -- JSON array per page
  token_profile      TEXT NOT NULL,  -- JSON: type ratio, spacing base, radius, color temp, contrast, motion
  created_at         TEXT NOT NULL
);
