package httpapi

import (
	"net/http"

	"ticketkit/internal/domain"
)

func (s *API) handleHolds(w http.ResponseWriter, r *http.Request) {
	writeError(w, domain.NewError(http.StatusNotImplemented, "not_implemented", "hold idempotency is not implemented yet"))
}
