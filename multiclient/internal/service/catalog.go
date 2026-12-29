package service

import (
	"context"

	"ticketkit/internal/domain"
	"ticketkit/internal/store"
)

type CatalogService struct {
	Events *store.EventStore
	Zones  *store.SeatZoneStore
}

func NewCatalogService(events *store.EventStore, zones *store.SeatZoneStore) *CatalogService {
	return &CatalogService{Events: events, Zones: zones}
}

type Page struct {
	Events []domain.Event
	Limit  int
	Total  int64
}

func (s *CatalogService) ListEvents(ctx context.Context, limit int) (Page, error) {
	if limit <= 0 || limit > 20 {
		limit = 20
	}
	items, err := s.Events.List(ctx, limit, nil)
	if err != nil {
		return Page{}, err
	}
	total, err := s.Events.Count(ctx)
	if err != nil {
		return Page{}, err
	}
	return Page{Events: items, Limit: limit, Total: total}, nil
}
