CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  venue TEXT NOT NULL,
  starts_at TEXT NOT NULL,
  status TEXT NOT NULL,
  description TEXT NOT NULL,
  price_min_minor INTEGER NOT NULL,
  price_max_minor INTEGER NOT NULL,
  currency TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seat_zones (
  id INTEGER PRIMARY KEY,
  event_id INTEGER NOT NULL REFERENCES events(id),
  code TEXT NOT NULL UNIQUE,
  section TEXT NOT NULL,
  row_label TEXT NOT NULL,
  seat_from INTEGER NOT NULL,
  seat_to INTEGER NOT NULL,
  total INTEGER NOT NULL,
  available INTEGER NOT NULL,
  price_minor INTEGER NOT NULL,
  currency TEXT NOT NULL,
  notes TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS client_configs (
  client_type TEXT PRIMARY KEY,
  page_size INTEGER NOT NULL,
  max_response_bytes INTEGER NOT NULL,
  allowed_origin TEXT NOT NULL,
  cache_ttl_seconds INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS holds (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  hold_code TEXT NOT NULL UNIQUE,
  idempotency_key TEXT NOT NULL UNIQUE,
  fingerprint TEXT NOT NULL,
  event_id INTEGER NOT NULL,
  zone_id INTEGER NOT NULL,
  quantity INTEGER NOT NULL,
  status TEXT NOT NULL,
  client_type TEXT NOT NULL,
  remaining_after INTEGER NOT NULL,
  created_at TEXT NOT NULL
);
