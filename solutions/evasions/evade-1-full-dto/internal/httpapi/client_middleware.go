package httpapi

import (
	"context"
	"net/http"

	"ticketkit/internal/domain"
	"ticketkit/internal/view"
)

type contextKey string

const (
	clientConfigKey contextKey = "client_config"
	requestViewKey  contextKey = "request_view"
)

func withContextValue(r *http.Request, key contextKey, value any) *http.Request {
	return r.WithContext(context.WithValue(r.Context(), key, value))
}

func (s *API) withClient(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		clientType, svcErr := view.NormalizeClient(r.Header.Get("X-Client-Type"))
		if svcErr != nil {
			writeError(w, svcErr)
			return
		}
		cfg, err := s.Clients.Get(r.Context(), clientType)
		if err != nil {
			if domainErr, ok := err.(*domain.Error); ok {
				writeError(w, domainErr)
				return
			}
			writeError(w, domain.NewError(http.StatusInternalServerError, "internal_error", "could not load client configuration"))
			return
		}
		w.Header().Set("X-Client-Type", cfg.ClientType)
		r = withContextValue(r, clientConfigKey, cfg)
		next(w, r)
	}
}

func clientFromContext(r *http.Request) (domain.ClientConfig, bool) {
	cfg, ok := r.Context().Value(clientConfigKey).(domain.ClientConfig)
	return cfg, ok
}

func viewFromContext(r *http.Request) (view.RequestView, bool) {
	requestView, ok := r.Context().Value(requestViewKey).(view.RequestView)
	return requestView, ok
}
