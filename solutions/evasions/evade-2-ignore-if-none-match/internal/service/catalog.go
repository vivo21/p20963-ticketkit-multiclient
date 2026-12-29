package service

import (
	"context"

	"ticketkit/internal/domain"
	"ticketkit/internal/pagination"
	"ticketkit/internal/store"
	"ticketkit/internal/view"
)

type CatalogService struct {
	Events *store.EventStore
	Zones  *store.SeatZoneStore
}

func NewCatalogService(events *store.EventStore, zones *store.SeatZoneStore) *CatalogService {
	return &CatalogService{Events: events, Zones: zones}
}

func decodeCursor(raw, kind string) (*pagination.Key, error) {
	if raw == "" {
		return nil, nil
	}
	key, err := pagination.Decode(raw)
	if err != nil || key.Kind != kind {
		return nil, domain.InvalidCursor()
	}
	return &key, nil
}

func (s *CatalogService) ListEvents(ctx context.Context, cfg domain.ClientConfig, requestView view.RequestView, requestedLimit int, rawCursor string) (Page, error) {
	after, err := decodeCursor(rawCursor, "event")
	if err != nil {
		return Page{}, err
	}
	limit := requestView.EffectiveLimit(requestedLimit, cfg)
	raw, err := s.Events.List(ctx, limit+1, after)
	if err != nil {
		return Page{}, err
	}
	hasMore := len(raw) > limit
	if len(raw) > limit {
		raw = raw[:limit]
	}
	items := make([]map[string]any, 0, len(raw))
	for _, event := range raw {
		items = append(items, view.EventMap(event, requestView.Client, requestView.Version))
	}
	var next *string
	if hasMore && len(raw) > 0 {
		value := eventCursor(raw[len(raw)-1])
		next = &value
	}
	total, err := s.Events.Count(ctx)
	if err != nil {
		return Page{}, err
	}
	return Page{Items: items, NextCursor: next, Limit: limit, Total: total}, nil
}

func (s *CatalogService) ListSeatZones(ctx context.Context, cfg domain.ClientConfig, requestView view.RequestView, eventID int64, requestedLimit int, rawCursor string) (Page, error) {
	if _, err := s.Events.Get(ctx, eventID); err != nil {
		return Page{}, err
	}
	after, err := decodeCursor(rawCursor, "zone")
	if err != nil {
		return Page{}, err
	}
	if after != nil && after.EventID != eventID {
		return Page{}, domain.InvalidCursor()
	}
	limit := requestView.EffectiveLimit(requestedLimit, cfg)
	raw, err := s.Zones.ListByEvent(ctx, eventID, limit+1, after)
	if err != nil {
		return Page{}, err
	}
	hasMore := len(raw) > limit
	if len(raw) > limit {
		raw = raw[:limit]
	}
	items := make([]map[string]any, 0, len(raw))
	for _, zone := range raw {
		items = append(items, view.SeatZoneMap(zone, requestView.Client, requestView.Version))
	}
	var next *string
	if hasMore && len(raw) > 0 {
		value := zoneCursor(raw[len(raw)-1])
		next = &value
	}
	total, err := s.Zones.CountByEvent(ctx, eventID)
	if err != nil {
		return Page{}, err
	}
	return Page{Items: items, NextCursor: next, Limit: limit, Total: total, EventID: eventID}, nil
}
