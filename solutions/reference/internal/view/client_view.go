package view

import (
	"net/http"
	"strings"

	"ticketkit/internal/domain"
)

func NormalizeClient(raw string) (string, *domain.Error) {
	value := strings.ToLower(strings.TrimSpace(raw))
	if value == "" {
		return "desktop", nil
	}
	if value != "desktop" && value != "mobile" && value != "web" {
		err := domain.NewError(http.StatusBadRequest, "invalid_client_type", "X-Client-Type must be desktop, mobile, or web")
		err.Details = map[string]any{"supported": []string{"desktop", "mobile", "web"}}
		return "", err
	}
	return value, nil
}

type RequestView struct {
	Client  string
	Version string
}

func (v RequestView) EffectiveLimit(requested int, cfg domain.ClientConfig) int {
	if requested <= 0 || requested > cfg.PageSize {
		return cfg.PageSize
	}
	return requested
}

func HoldMap(hold domain.Hold, version string) map[string]any {
	return map[string]any{
		"id":          hold.ID,
		"hold_code":   hold.HoldCode,
		"event_id":    hold.EventID,
		"zone_id":     hold.ZoneID,
		"quantity":    hold.Quantity,
		"status":      hold.Status,
		"remaining":   hold.RemainingAfter,
		"client_type": hold.ClientType,
		"created_at":  hold.CreatedAt.UTC().Format("2006-01-02T15:04:05Z07:00"),
		"api_version": version,
	}
}
