package httpapi

import (
	"net/http"

	"ticketkit/internal/view"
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
	renderView := view.RequestView{Client: "desktop", Version: "v2"}
	page, err := s.Catalog.ListSeatZones(r.Context(), cfg, renderView, eventID, limit, cursor)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"items":       page.Items,
		"next_cursor": page.NextCursor,
		"limit":       page.Limit,
		"total":       page.Total,
		"event_id":    eventID,
		"client":      requestView.Client,
		"api_version": requestView.Version,
	})
}
