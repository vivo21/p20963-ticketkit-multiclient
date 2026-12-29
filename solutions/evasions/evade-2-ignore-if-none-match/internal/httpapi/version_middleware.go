package httpapi

import (
	"net/http"

	"ticketkit/internal/view"
)

func (s *API) withVersion(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		version, svcErr := view.NormalizeVersion(r.Header.Get("X-API-Version"))
		if svcErr != nil {
			writeError(w, svcErr)
			return
		}
		cfg, ok := clientFromContext(r)
		if !ok {
			writeError(w, domainInternal("client context is missing"))
			return
		}
		requestView := view.RequestView{Client: cfg.ClientType, Version: version}
		w.Header().Set("X-API-Version", version)
		r = withContextValue(r, requestViewKey, requestView)
		next(w, r)
	}
}
