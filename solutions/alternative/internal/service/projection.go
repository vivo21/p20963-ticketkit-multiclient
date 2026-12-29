package service

import (
	"time"

	"ticketkit/internal/domain"
	"ticketkit/internal/pagination"
)

type Page struct {
	Items      []map[string]any
	NextCursor *string
	Limit      int
	Total      int64
	EventID    int64
}

func eventCursor(event domain.Event) string {
	return pagination.Encode(pagination.Key{
		Kind: "event",
		Sort: event.StartsAt.UTC().Format(time.RFC3339),
		ID:   event.ID,
	})
}

func zoneCursor(zone domain.SeatZone) string {
	return pagination.Encode(pagination.Key{
		Kind:    "zone",
		Sort:    zone.Code,
		ID:      zone.ID,
		EventID: zone.EventID,
	})
}
