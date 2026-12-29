package httpapi

import (
	"net/http"
	"strconv"

	"ticketkit/internal/domain"
)

func parseListQuery(r *http.Request, cfg domain.ClientConfig) (int, string, *domain.Error) {
	query := r.URL.Query()
	limit := cfg.PageSize
	if values, ok := query["limit"]; ok {
		if len(values) != 1 {
			return 0, "", domain.InvalidQuery("limit must appear once")
		}
		parsed, err := strconv.Atoi(values[0])
		if err != nil || parsed < 1 || parsed > 50 {
			return 0, "", domain.InvalidQuery("limit must be an integer from 1 to 50")
		}
		limit = parsed
	}
	cursor := ""
	if values, ok := query["cursor"]; ok {
		if len(values) != 1 {
			return 0, "", domain.InvalidCursor()
		}
		cursor = values[0]
	}
	return limit, cursor, nil
}

func parsePathID(raw string) (int64, *domain.Error) {
	value, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || value <= 0 {
		return 0, domain.InvalidQuery("path id must be a positive integer")
	}
	return value, nil
}
