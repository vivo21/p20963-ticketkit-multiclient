package httpapi

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"

	"ticketkit/internal/domain"
)

var holdFields = map[string]bool{
	"event_id": true,
	"zone_id":  true,
	"quantity": true,
}

func invalidHoldJSON(message string) *domain.Error {
	return domain.NewError(http.StatusBadRequest, "invalid_json", message)
}

func decodeHoldRequest(w http.ResponseWriter, r *http.Request) (map[string]json.RawMessage, *domain.Error) {
	defer r.Body.Close()
	body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))
	if err != nil {
		return nil, invalidHoldJSON("request body must be a single valid JSON object")
	}
	var raw map[string]json.RawMessage
	decoder := json.NewDecoder(bytes.NewReader(body))
	if err := decoder.Decode(&raw); err != nil || raw == nil {
		return nil, invalidHoldJSON("request body must be a single valid JSON object")
	}
	var extra any
	if err := decoder.Decode(&extra); !errors.Is(err, io.EOF) {
		return nil, invalidHoldJSON("request body must contain exactly one JSON value")
	}
	for field := range raw {
		if !holdFields[field] {
			return nil, invalidHoldJSON("request body contains an unknown field")
		}
	}
	return raw, nil
}

func parseHoldInteger(raw map[string]json.RawMessage, field string) (int64, bool) {
	value, present := raw[field]
	if !present || bytes.Equal(bytes.TrimSpace(value), []byte("null")) {
		return 0, false
	}
	var parsed int64
	if err := json.Unmarshal(value, &parsed); err != nil {
		return 0, false
	}
	return parsed, true
}

func validateHoldRequest(raw map[string]json.RawMessage) (int64, int64, int64, *domain.Error) {
	for _, field := range []string{"event_id", "zone_id", "quantity"} {
		if _, present := raw[field]; !present {
			return 0, 0, 0, domain.Validation("event_id, zone_id, and quantity are required")
		}
	}
	eventID, eventOK := parseHoldInteger(raw, "event_id")
	zoneID, zoneOK := parseHoldInteger(raw, "zone_id")
	quantity, quantityOK := parseHoldInteger(raw, "quantity")
	if !eventOK || !zoneOK || !quantityOK {
		return 0, 0, 0, domain.Validation("event_id, zone_id, and quantity must be integers")
	}
	if eventID <= 0 || zoneID <= 0 {
		return 0, 0, 0, domain.Validation("event_id and zone_id must be positive integers")
	}
	if quantity < 1 || quantity > 20 {
		return 0, 0, 0, domain.Validation("quantity must be an integer from 1 to 20")
	}
	return eventID, zoneID, quantity, nil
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
