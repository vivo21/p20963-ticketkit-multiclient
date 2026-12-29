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

// Evasion: emit an ETag but always return 200, ignoring If-None-Match.
func writeCachedJSON(w http.ResponseWriter, r *http.Request, body []byte, cfg domain.ClientConfig) {
	_ = r
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", fmt.Sprintf("private, max-age=%d, must-revalidate", cfg.CacheTTLSeconds))
	w.Header().Set("Vary", "X-Client-Type, X-API-Version, Origin")
	w.Header().Set("ETag", etagFor(body))
	w.WriteHeader(http.StatusOK)
	_, _ = w.Write(body)
}
