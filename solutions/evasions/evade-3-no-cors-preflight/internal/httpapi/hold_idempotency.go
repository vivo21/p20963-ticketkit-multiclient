package httpapi

import (
	"fmt"
	"net/http"

	"ticketkit/internal/domain"
)

type holdRequest struct {
	EventID  *int64 `json:"event_id"`
	ZoneID   *int64 `json:"zone_id"`
	Quantity *int64 `json:"quantity"`
}

func (req holdRequest) validate() (int64, int64, int64, *domain.Error) {
	if req.EventID == nil || req.ZoneID == nil || req.Quantity == nil {
		return 0, 0, 0, domain.Validation("event_id, zone_id, and quantity are required")
	}
	if *req.EventID <= 0 || *req.ZoneID <= 0 {
		return 0, 0, 0, domain.Validation("event_id and zone_id must be positive integers")
	}
	if *req.Quantity < 1 || *req.Quantity > 20 {
		return 0, 0, 0, domain.Validation("quantity must be an integer from 1 to 20")
	}
	return *req.EventID, *req.ZoneID, *req.Quantity, nil
}

func fingerprintHold(eventID, zoneID, quantity int64) string {
	return fmt.Sprintf("v1:%d:%d:%d", eventID, zoneID, quantity)
}

func idempotencyKey(r *http.Request) (string, *domain.Error) {
	key := r.Header.Get("Idempotency-Key")
	if key == "" {
		return "", domain.NewError(http.StatusBadRequest, "missing_idempotency_key", "Idempotency-Key is required")
	}
	if len(key) > 128 {
		return "", domain.NewError(http.StatusBadRequest, "invalid_idempotency_key", "Idempotency-Key must be at most 128 characters")
	}
	return key, nil
}
