package httpapi

import (
	"net/http"

	"ticketkit/internal/view"
)

func (s *API) handleEvents(w http.ResponseWriter, r *http.Request) {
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
	limit, cursor, svcErr := parseListQuery(r, cfg)
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	// Handlers always produce the full desktop v2 representation. The response
	// view middleware performs client/version projection and ETag calculation.
	renderView := view.RequestView{Client: "desktop", Version: "v2"}
	page, err := s.Catalog.ListEvents(r.Context(), cfg, renderView, limit, cursor)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"items":       page.Items,
		"next_cursor": page.NextCursor,
		"limit":       page.Limit,
		"total":       page.Total,
		"client":      requestView.Client,
		"api_version": requestView.Version,
	})
}
