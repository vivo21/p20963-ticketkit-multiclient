package store

import (
	"context"
	"database/sql"
	"fmt"
	"time"

	"ticketkit/internal/domain"
	"ticketkit/internal/pagination"
)

type EventStore struct {
	db *DB
}

func NewEventStore(db *DB) *EventStore {
	return &EventStore{db: db}
}

const eventColumns = `
	e.id, e.code, e.name, e.venue, e.starts_at, e.status, e.description,
	e.price_min_minor, e.price_max_minor, e.currency,
	(SELECT COUNT(*) FROM seat_zones z WHERE z.event_id = e.id) AS seat_zone_count,
	(SELECT COALESCE(SUM(z.available), 0) FROM seat_zones z WHERE z.event_id = e.id) AS available_seats`

func scanEvent(scanner interface{ Scan(...any) error }) (domain.Event, error) {
	var event domain.Event
	var startsAt string
	err := scanner.Scan(
		&event.ID, &event.Code, &event.Name, &event.Venue, &startsAt,
		&event.Status, &event.Description, &event.PriceMinMinor, &event.PriceMaxMinor,
		&event.Currency, &event.SeatZoneCount, &event.AvailableSeats,
	)
	if err != nil {
		return event, err
	}
	parsed, err := time.Parse(time.RFC3339, startsAt)
	if err != nil {
		return event, fmt.Errorf("parse starts_at %q: %w", startsAt, err)
	}
	event.StartsAt = parsed.UTC()
	return event, nil
}

func (s *EventStore) List(ctx context.Context, limit int, after *pagination.Key) ([]domain.Event, error) {
	query := "SELECT " + eventColumns + " FROM events e"
	args := make([]any, 0, 4)
	if after != nil {
		if after.Kind != "event" {
			return nil, domain.InvalidCursor()
		}
		query += " WHERE (e.starts_at > ? OR (e.starts_at = ? AND e.id > ?))"
		args = append(args, after.Sort, after.Sort, after.ID)
	}
	query += " ORDER BY e.starts_at ASC, e.id ASC LIMIT ?"
	args = append(args, limit)
	rows, err := s.db.SQL.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	items := make([]domain.Event, 0, limit)
	for rows.Next() {
		event, err := scanEvent(rows)
		if err != nil {
			return nil, err
		}
		items = append(items, event)
	}
	return items, rows.Err()
}

func (s *EventStore) Count(ctx context.Context) (int64, error) {
	var count int64
	if err := s.db.SQL.QueryRowContext(ctx, "SELECT COUNT(*) FROM events").Scan(&count); err != nil {
		return 0, err
	}
	return count, nil
}

func (s *EventStore) Get(ctx context.Context, id int64) (domain.Event, error) {
	row := s.db.SQL.QueryRowContext(ctx, "SELECT "+eventColumns+" FROM events e WHERE e.id = ?", id)
	event, err := scanEvent(row)
	if err == sql.ErrNoRows {
		return event, domain.NotFound("event was not found")
	}
	return event, err
}
