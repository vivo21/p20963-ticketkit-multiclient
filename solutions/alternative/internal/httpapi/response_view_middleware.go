package httpapi

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"

	"ticketkit/internal/domain"
)

type responseBuffer struct {
	header http.Header
	status int
	body   bytes.Buffer
}

func (b *responseBuffer) Header() http.Header {
	return b.header
}

func (b *responseBuffer) WriteHeader(status int) {
	if b.status == 0 {
		b.status = status
	}
}

func (b *responseBuffer) Write(p []byte) (int, error) {
	if b.status == 0 {
		b.status = http.StatusOK
	}
	return b.body.Write(p)
}

// withResponseView is the second implementation's central projection layer:
// handlers emit full desktop v2 payloads, this middleware projects the JSON
// body per client/version and computes the ETag from the final bytes.
func (s *API) withResponseView(next http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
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
		if svcErr := applyCORS(w, r, cfg); svcErr != nil {
			writeError(w, svcErr)
			return
		}

		buffer := &responseBuffer{header: w.Header()}
		next(buffer, r)
		if buffer.status == 0 {
			buffer.status = http.StatusOK
		}
		if buffer.status != http.StatusOK {
			w.WriteHeader(buffer.status)
			_, _ = w.Write(buffer.body.Bytes())
			return
		}

		var payload map[string]any
		if err := json.Unmarshal(buffer.body.Bytes(), &payload); err != nil {
			writeError(w, domainInternal("could not decode the response for projection"))
			return
		}
		items, _ := payload["items"].([]any)
		_, isZonePage := payload["event_id"]
		for index, item := range items {
			record, ok := item.(map[string]any)
			if !ok {
				continue
			}
			if isZonePage {
				items[index] = projectZone(record, requestView.Client, requestView.Version)
			} else {
				items[index] = projectEvent(record, requestView.Client, requestView.Version)
			}
		}
		payload["items"] = items
		body, err := json.Marshal(payload)
		if err != nil {
			writeError(w, domainInternal("could not encode the projected response"))
			return
		}
		if cfg.MaxResponseBytes > 0 && len(body) > cfg.MaxResponseBytes {
			writeError(w, domain.NewError(http.StatusRequestEntityTooLarge, "response_too_large", "response exceeds the client byte budget"))
			return
		}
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
}

func copyKeys(source map[string]any, keys ...string) map[string]any {
	target := make(map[string]any, len(keys)+4)
	for _, key := range keys {
		if value, ok := source[key]; ok {
			target[key] = value
		}
	}
	return target
}

func centsString(value any) string {
	var cents int64
	switch typed := value.(type) {
	case float64:
		cents = int64(typed)
	case int64:
		cents = typed
	case json.Number:
		cents, _ = typed.Int64()
	}
	return fmt.Sprintf("%d.%02d", cents/100, cents%100)
}

func projectEvent(raw map[string]any, client, version string) map[string]any {
	out := copyKeys(raw, "id", "code", "name", "venue", "starts_at", "status", "seat_zone_count", "available_seats")
	if client == "mobile" {
		if version == "v1" {
			out["price_min"] = centsString(raw["price_min_minor"])
		} else {
			out["price_min_minor"] = raw["price_min_minor"]
			out["currency"] = raw["currency"]
		}
		return out
	}
	out["description"] = raw["description"]
	if version == "v1" {
		out["price_min"] = centsString(raw["price_min_minor"])
		out["price_max"] = centsString(raw["price_max_minor"])
	} else {
		out["price_min_minor"] = raw["price_min_minor"]
		out["price_max_minor"] = raw["price_max_minor"]
		out["currency"] = raw["currency"]
	}
	return out
}

func projectZone(raw map[string]any, client, version string) map[string]any {
	out := copyKeys(raw, "id", "event_id", "code", "section", "available")
	if client == "mobile" {
		if version == "v1" {
			out["price"] = centsString(raw["price_minor"])
		} else {
			out["price_minor"] = raw["price_minor"]
			out["currency"] = raw["currency"]
		}
		return out
	}
	out["row_label"] = raw["row_label"]
	out["seat_from"] = raw["seat_from"]
	out["seat_to"] = raw["seat_to"]
	out["total"] = raw["total"]
	if version == "v1" {
		out["price"] = centsString(raw["price_minor"])
	} else {
		out["price_minor"] = raw["price_minor"]
		out["currency"] = raw["currency"]
	}
	if client != "web" {
		out["notes"] = raw["notes"]
	}
	return out
}
