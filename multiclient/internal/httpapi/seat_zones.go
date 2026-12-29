package httpapi

import (
	"net/http"

	"ticketkit/internal/domain"
)

func (s *API) handleSeatZones(w http.ResponseWriter, r *http.Request) {
	writeError(w, domain.NewError(http.StatusNotImplemented, "not_implemented", "seat-zone projection is not implemented yet"))
}
