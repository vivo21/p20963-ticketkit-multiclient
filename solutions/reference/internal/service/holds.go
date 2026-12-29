package service

import (
	"context"
	"time"

	"ticketkit/internal/domain"
	"ticketkit/internal/store"
)

type HoldService struct {
	Holds *store.HoldStore
}

func NewHoldService(holds *store.HoldStore) *HoldService {
	return &HoldService{Holds: holds}
}

func (s *HoldService) Create(ctx context.Context, key, fingerprint string, eventID, zoneID, quantity int64, clientType string, now time.Time) (domain.Hold, bool, error) {
	return s.Holds.Create(ctx, key, fingerprint, eventID, zoneID, quantity, clientType, now)
}
