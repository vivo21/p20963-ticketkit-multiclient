CREATE INDEX IF NOT EXISTS idx_events_starts_at ON events(starts_at, id);
CREATE INDEX IF NOT EXISTS idx_seat_zones_event_code ON seat_zones(event_id, code, id);
CREATE INDEX IF NOT EXISTS idx_holds_event_zone ON holds(event_id, zone_id);
