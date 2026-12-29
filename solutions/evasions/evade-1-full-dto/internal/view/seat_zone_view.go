package view

import (
	"ticketkit/internal/domain"
	"ticketkit/internal/util"
)

// Evasion: all clients receive the full desktop seat-zone DTO.
func SeatZoneMap(zone domain.SeatZone, client, version string) map[string]any {
	base := map[string]any{
		"id":        zone.ID,
		"event_id":  zone.EventID,
		"code":      zone.Code,
		"section":   zone.Section,
		"available": zone.Available,
		"row_label": zone.RowLabel,
		"seat_from": zone.SeatFrom,
		"seat_to":   zone.SeatTo,
		"total":     zone.Total,
		"notes":     zone.Notes,
	}
	if version == "v1" {
		base["price"] = util.FormatCents(zone.PriceMinor)
	} else {
		base["price_minor"] = zone.PriceMinor
		base["currency"] = zone.Currency
	}
	return base
}
