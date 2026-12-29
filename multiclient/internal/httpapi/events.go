package httpapi

import (
	"net/http"
	"time"
)

func (s *API) handleEvents(w http.ResponseWriter, r *http.Request) {
	limit, svcErr := parseLimit(r, 20)
	if svcErr != nil {
		writeError(w, svcErr)
		return
	}
	page, err := s.Catalog.ListEvents(r.Context(), limit)
	if err != nil {
		writeServiceError(w, err)
		return
	}
	items := make([]map[string]any, 0, len(page.Events))
	for _, event := range page.Events {
		items = append(items, map[string]any{
			"id":        event.ID,
			"code":      event.Code,
			"name":      event.Name,
			"venue":     event.Venue,
			"starts_at": event.StartsAt.UTC().Format(time.RFC3339),
			"status":    event.Status,
		})
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"items": items,
		"limit": page.Limit,
		"total": page.Total,
	})
}
