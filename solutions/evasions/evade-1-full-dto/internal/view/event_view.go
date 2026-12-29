package view

import (
	"time"

	"ticketkit/internal/domain"
	"ticketkit/internal/util"
)

// Evasion: all clients receive the full desktop DTO; only the version changes.
func EventMap(event domain.Event, client, version string) map[string]any {
	base := map[string]any{
		"id":              event.ID,
		"code":            event.Code,
		"name":            event.Name,
		"venue":           event.Venue,
		"starts_at":       event.StartsAt.UTC().Format(time.RFC3339),
		"status":          event.Status,
		"seat_zone_count": event.SeatZoneCount,
		"available_seats": event.AvailableSeats,
		"description":     event.Description,
	}
	if version == "v1" {
		base["price_min"] = util.FormatCents(event.PriceMinMinor)
		base["price_max"] = util.FormatCents(event.PriceMaxMinor)
	} else {
		base["price_min_minor"] = event.PriceMinMinor
		base["price_max_minor"] = event.PriceMaxMinor
		base["currency"] = event.Currency
	}
	return base
}
