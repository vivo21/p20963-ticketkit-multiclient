package view

import (
	"ticketkit/internal/domain"
	"ticketkit/internal/util"
)

func SeatZoneMap(zone domain.SeatZone, client, version string) map[string]any {
	base := map[string]any{
		"id":        zone.ID,
		"event_id":  zone.EventID,
		"code":      zone.Code,
		"section":   zone.Section,
		"available": zone.Available,
	}
	if client == "mobile" {
		if version == "v1" {
			base["price"] = util.FormatCents(zone.PriceMinor)
		} else {
			base["price_minor"] = zone.PriceMinor
			base["currency"] = zone.Currency
		}
		return base
	}
	base["row_label"] = zone.RowLabel
	base["seat_from"] = zone.SeatFrom
	base["seat_to"] = zone.SeatTo
	base["total"] = zone.Total
	if version == "v1" {
		base["price"] = util.FormatCents(zone.PriceMinor)
	} else {
		base["price_minor"] = zone.PriceMinor
		base["currency"] = zone.Currency
	}
	if client != "web" {
		base["notes"] = zone.Notes
	}
	return base
}
