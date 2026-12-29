package store

import (
	"context"
	"database/sql"
	"fmt"
	"net/http"
	"time"

	"ticketkit/internal/domain"
)

type HoldStore struct {
	db *DB
}

func NewHoldStore(db *DB) *HoldStore {
	return &HoldStore{db: db}
}

func scanHold(scanner interface{ Scan(...any) error }) (domain.Hold, error) {
	var hold domain.Hold
	var createdAt string
	err := scanner.Scan(
		&hold.ID, &hold.HoldCode, &hold.IdempotencyKey, &hold.Fingerprint,
		&hold.EventID, &hold.ZoneID, &hold.Quantity, &hold.Status,
		&hold.ClientType, &hold.RemainingAfter, &createdAt,
	)
	if err != nil {
		return hold, err
	}
	parsed, err := time.Parse(time.RFC3339Nano, createdAt)
	if err != nil {
		return hold, fmt.Errorf("parse hold created_at: %w", err)
	}
	hold.CreatedAt = parsed.UTC()
	return hold, nil
}

const holdColumns = `id, hold_code, idempotency_key, fingerprint, event_id, zone_id, quantity, status, client_type, remaining_after, created_at`

func (s *HoldStore) Create(ctx context.Context, key, fingerprint string, eventID, zoneID, quantity int64, clientType string, now time.Time) (domain.Hold, bool, error) {
	tx, err := s.db.SQL.BeginTx(ctx, nil)
	if err != nil {
		return domain.Hold{}, false, err
	}
	defer func() { _ = tx.Rollback() }()

	existing, err := scanHold(tx.QueryRowContext(ctx,
		"SELECT "+holdColumns+" FROM holds WHERE idempotency_key = ?", key))
	if err == nil {
		if existing.Fingerprint != fingerprint {
			return domain.Hold{}, false, domain.NewError(http.StatusConflict, "idempotency_conflict", "the idempotency key was already used with a different payload")
		}
		if err := tx.Commit(); err != nil {
			return domain.Hold{}, false, err
		}
		return existing, true, nil
	}
	if err != sql.ErrNoRows {
		return domain.Hold{}, false, err
	}

	var eventExists int
	if err := tx.QueryRowContext(ctx, "SELECT COUNT(*) FROM events WHERE id = ?", eventID).Scan(&eventExists); err != nil {
		return domain.Hold{}, false, err
	}
	if eventExists == 0 {
		return domain.Hold{}, false, domain.NotFound("event was not found")
	}

	var zoneEventID, available int64
	err = tx.QueryRowContext(ctx,
		"SELECT event_id, available FROM seat_zones WHERE id = ?", zoneID,
	).Scan(&zoneEventID, &available)
	if err == sql.ErrNoRows {
		return domain.Hold{}, false, domain.NotFound("seat zone was not found")
	}
	if err != nil {
		return domain.Hold{}, false, err
	}
	if zoneEventID != eventID {
		return domain.Hold{}, false, domain.Validation("seat zone does not belong to the event")
	}
	if available < quantity {
		return domain.Hold{}, false, domain.NewError(http.StatusConflict, "insufficient_availability", "not enough seats remain in this zone")
	}

	var nextID int64
	if err := tx.QueryRowContext(ctx, "SELECT COALESCE(MAX(id), 0) + 1 FROM holds").Scan(&nextID); err != nil {
		return domain.Hold{}, false, err
	}
	holdCode := fmt.Sprintf("H-%06d", nextID)
	createdAt := now.UTC().Format(time.RFC3339Nano)
	remaining := available - quantity
	result, err := tx.ExecContext(ctx,
		"UPDATE seat_zones SET available = available - ? WHERE id = ? AND available >= ?",
		quantity, zoneID, quantity,
	)
	if err != nil {
		return domain.Hold{}, false, err
	}
	affected, err := result.RowsAffected()
	if err != nil {
		return domain.Hold{}, false, err
	}
	if affected != 1 {
		return domain.Hold{}, false, domain.NewError(http.StatusConflict, "insufficient_availability", "not enough seats remain in this zone")
	}
	if _, err := tx.ExecContext(ctx,
		`INSERT INTO holds
		 (id, hold_code, idempotency_key, fingerprint, event_id, zone_id, quantity, status, client_type, remaining_after, created_at)
		 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		nextID, holdCode, key, fingerprint, eventID, zoneID, quantity, "held", clientType, remaining, createdAt,
	); err != nil {
		return domain.Hold{}, false, err
	}
	if err := tx.Commit(); err != nil {
		return domain.Hold{}, false, err
	}
	return domain.Hold{
		ID: nextID, HoldCode: holdCode, IdempotencyKey: key, Fingerprint: fingerprint,
		EventID: eventID, ZoneID: zoneID, Quantity: quantity, Status: "held",
		ClientType: clientType, RemainingAfter: remaining, CreatedAt: now.UTC(),
	}, false, nil
}
