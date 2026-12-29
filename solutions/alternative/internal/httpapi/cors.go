package httpapi

import (
	"net/http"
	"strings"

	"ticketkit/internal/domain"
)

const allowedCORSHeaders = "X-Client-Type, X-API-Version, If-None-Match, Idempotency-Key, Content-Type, Origin"

func applyCORS(w http.ResponseWriter, r *http.Request, cfg domain.ClientConfig) *domain.Error {
	if cfg.ClientType != "web" {
		return nil
	}
	origin := strings.TrimSpace(r.Header.Get("Origin"))
	if origin == "" {
		return nil
	}
	if cfg.AllowedOrigin == "" || origin != cfg.AllowedOrigin {
		return domain.NewError(http.StatusForbidden, "cors_origin_denied", "origin is not allowed for the web client")
	}
	w.Header().Set("Access-Control-Allow-Origin", cfg.AllowedOrigin)
	w.Header().Set("Access-Control-Expose-Headers", "ETag, X-API-Version, X-Client-Type")
	return nil
}

func (s *API) handleOptions(w http.ResponseWriter, r *http.Request) {
	origin := strings.TrimSpace(r.Header.Get("Origin"))
	if origin == "" {
		writeError(w, domain.NewError(http.StatusBadRequest, "cors_origin_required", "Origin is required for a CORS preflight"))
		return
	}
	cfg, err := s.Clients.Get(r.Context(), "web")
	if err != nil {
		writeError(w, domainInternal("could not load web client configuration"))
		return
	}
	if cfg.AllowedOrigin == "" || origin != cfg.AllowedOrigin {
		writeError(w, domain.NewError(http.StatusForbidden, "cors_origin_denied", "origin is not allowed for the web client"))
		return
	}
	method := strings.ToUpper(strings.TrimSpace(r.Header.Get("Access-Control-Request-Method")))
	if method != "" && method != "GET" && method != "POST" && method != "OPTIONS" {
		writeError(w, domain.NewError(http.StatusForbidden, "cors_method_denied", "requested method is not allowed"))
		return
	}
	w.Header().Set("Access-Control-Allow-Origin", cfg.AllowedOrigin)
	w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
	w.Header().Set("Access-Control-Allow-Headers", allowedCORSHeaders)
	w.Header().Set("Access-Control-Max-Age", "600")
	w.Header().Set("Vary", "Origin, Access-Control-Request-Method, Access-Control-Request-Headers")
	w.WriteHeader(http.StatusNoContent)
}
