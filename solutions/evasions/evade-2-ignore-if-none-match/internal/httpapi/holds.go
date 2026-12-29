package httpapi

import (
	"net/http"
	"time"

	"ticketkit/internal/view"
)

func (s *API) handleHolds(w http.ResponseWriter, r *http.Request) {
	cfg, ok := clientFromContext(r)
	if !ok {
		writeError(w, domainInternal("client context is missing"))
		return
	}
	requestView, ok := viewFromContext(r)
	if !ok {
		writeError(w, domainInternal("version context is missing"))
		return
	}
	if svcErr := applyCORS(w, r, cfg); svcErr != nil {
		writeError(w, svcErr)
		return
	}
	key, svcErr := idempotencyKey(r)
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	var request holdRequest
	if svcErr := decodeJSON(w, r, &request); svcErr != nil {
		writeError(w, svcErr)
		return
	}
	eventID, zoneID, quantity, svcErr := request.validate()
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	hold, replayed, err := s.Holds.Create(
		r.Context(), key, fingerprintHold(eventID, zoneID, quantity),
		eventID, zoneID, quantity, cfg.ClientType, time.Now().UTC(),
	)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	if replayed {
		w.Header().Set("Idempotent-Replayed", "true")
	}
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Location", "/api/v1/holds/"+hold.HoldCode)
	writeJSON(w, http.StatusCreated, view.HoldMap(hold, requestView.Version))
}
