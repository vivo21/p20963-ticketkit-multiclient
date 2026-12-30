package httpapi

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net/http"
	"strings"

	"ticketkit/internal/domain"
)

func etagFor(body []byte) string {
	sum := sha256.Sum256(body)
	return `"` + hex.EncodeToString(sum[:]) + `"`
}

func etagForRequest(r *http.Request, body []byte) string {
	cfg, _ := clientFromContext(r)
	requestView, _ := viewFromContext(r)
	digest := sha256.New()
	digest.Write([]byte(cfg.ClientType))
	digest.Write([]byte{0})
	digest.Write([]byte(requestView.Version))
	digest.Write([]byte{0})
	digest.Write(body)
	return `"` + hex.EncodeToString(digest.Sum(nil)) + `"`
}

func etagMatches(header, current string) bool {
	for _, candidate := range strings.Split(header, ",") {
		candidate = strings.TrimSpace(candidate)
		if candidate == "*" {
			return true
		}
		candidate = strings.TrimPrefix(candidate, "W/")
		if candidate == current {
			return true
		}
	}
	return false
}

func writeCachedJSON(w http.ResponseWriter, r *http.Request, body []byte, cfg domain.ClientConfig) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", fmt.Sprintf("private, max-age=%d, must-revalidate", cfg.CacheTTLSeconds))
	w.Header().Set("Vary", "X-Client-Type, X-API-Version, Origin")
	etag := etagForRequest(r, body)
	w.Header().Set("ETag", etag)
	if etagMatches(r.Header.Get("If-None-Match"), etag) {
		w.WriteHeader(http.StatusNotModified)
		return
	}
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(body)
}
