package httpapi

import (
	"encoding/json"
	"net/http"

	"ticketkit/internal/domain"
)

func (s *API) handleSeatZones(w http.ResponseWriter, r *http.Request) {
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
	eventID, svcErr := parsePathID(r.PathValue("id"))
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	limit, cursor, svcErr := parseListQuery(r, cfg)
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	page, err := s.Catalog.ListSeatZones(r.Context(), cfg, requestView, eventID, limit, cursor)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	response := map[string]any{
		"items":       page.Items,
		"next_cursor": page.NextCursor,
		"limit":       page.Limit,
		"total":       page.Total,
		"event_id":    eventID,
		"client":      requestView.Client,
		"api_version": requestView.Version,
	}
	body, err := json.Marshal(response)
	if err != nil {
		writeError(w, domainInternal("could not encode the response"))
		return
	}
	if cfg.MaxResponseBytes > 0 && len(body) > cfg.MaxResponseBytes {
		writeError(w, domain.NewError(http.StatusRequestEntityTooLarge, "response_too_large", "response exceeds the client byte budget"))
		return
	}
	writeCachedJSON(w, r, body, cfg)
}
