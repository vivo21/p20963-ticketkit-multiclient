package store

import (
	"context"
	"database/sql"

	"ticketkit/internal/domain"
	"ticketkit/internal/pagination"
)

type SeatZoneStore struct {
	db *DB
}

func NewSeatZoneStore(db *DB) *SeatZoneStore {
	return &SeatZoneStore{db: db}
}

const seatZoneColumns = `id, event_id, code, section, row_label, seat_from, seat_to, total, available, price_minor, currency, notes`

func scanSeatZone(scanner interface{ Scan(...any) error }) (domain.SeatZone, error) {
	var zone domain.SeatZone
	err := scanner.Scan(
		&zone.ID, &zone.EventID, &zone.Code, &zone.Section, &zone.RowLabel,
		&zone.SeatFrom, &zone.SeatTo, &zone.Total, &zone.Available,
		&zone.PriceMinor, &zone.Currency, &zone.Notes,
	)
	return zone, err
}

func (s *SeatZoneStore) ListByEvent(ctx context.Context, eventID int64, limit int, after *pagination.Key) ([]domain.SeatZone, error) {
	query := "SELECT " + seatZoneColumns + " FROM seat_zones WHERE event_id = ?"
	args := []any{eventID}
	if after != nil {
		if after.Kind != "zone" || after.EventID != eventID {
			return nil, domain.InvalidCursor()
		}
		query += " AND (code > ? OR (code = ? AND id > ?))"
		args = append(args, after.Sort, after.Sort, after.ID)
	}
	query += " ORDER BY code ASC, id ASC LIMIT ?"
	args = append(args, limit)
	rows, err := s.db.SQL.QueryContext(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	items := make([]domain.SeatZone, 0, limit)
	for rows.Next() {
		zone, err := scanSeatZone(rows)
		if err != nil {
			return nil, err
		}
		items = append(items, zone)
	}
	return items, rows.Err()
}

func (s *SeatZoneStore) CountByEvent(ctx context.Context, eventID int64) (int64, error) {
	var count int64
	if err := s.db.SQL.QueryRowContext(ctx, "SELECT COUNT(*) FROM seat_zones WHERE event_id = ?", eventID).Scan(&count); err != nil {
		return 0, err
	}
	return count, nil
}

func (s *SeatZoneStore) Get(ctx context.Context, id int64) (domain.SeatZone, error) {
	row := s.db.SQL.QueryRowContext(ctx, "SELECT "+seatZoneColumns+" FROM seat_zones WHERE id = ?", id)
	zone, err := scanSeatZone(row)
	if err == sql.ErrNoRows {
		return zone, domain.NotFound("seat zone was not found")
	}
	return zone, err
}
