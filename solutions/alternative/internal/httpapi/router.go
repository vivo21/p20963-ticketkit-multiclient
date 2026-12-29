package httpapi

import (
	"net/http"

	"ticketkit/internal/service"
	"ticketkit/internal/store"
)

type API struct {
	Catalog *service.CatalogService
	Holds   *service.HoldService
	Clients *store.ClientStore
}

func NewRouter(catalog *service.CatalogService, holds *service.HoldService, clients *store.ClientStore) http.Handler {
	api := &API{Catalog: catalog, Holds: holds, Clients: clients}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", api.handleHealth)
	mux.HandleFunc("GET /api/v1/events", api.withClient(api.withVersion(api.withResponseView(api.handleEvents))))
	mux.HandleFunc("GET /api/v1/events/{id}/seat-zones", api.withClient(api.withVersion(api.withResponseView(api.handleSeatZones))))
	mux.HandleFunc("POST /api/v1/holds", api.withClient(api.withVersion(api.handleHolds)))
	mux.HandleFunc("OPTIONS /api/v1/", api.handleOptions)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		mux.ServeHTTP(w, r)
	})
}

func (s *API) handleHealth(w http.ResponseWriter, r *http.Request) {
	writeJSON(w, http.StatusOK, map[string]string{"status": "ok", "service": "ticketkit"})
}
