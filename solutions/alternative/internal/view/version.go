package view

import (
	"net/http"
	"strings"

	"ticketkit/internal/domain"
)

func NormalizeVersion(raw string) (string, *domain.Error) {
	value := strings.ToLower(strings.TrimSpace(raw))
	if value == "" {
		return "v2", nil
	}
	if value != "v1" && value != "v2" {
		err := domain.NewError(http.StatusBadRequest, "unsupported_api_version", "X-API-Version must be v1 or v2")
		err.Details = map[string]any{"supported": []string{"v1", "v2"}}
		return "", err
	}
	return value, nil
}
