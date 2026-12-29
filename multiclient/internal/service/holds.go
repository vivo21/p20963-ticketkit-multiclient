package service

import "ticketkit/internal/store"

type HoldService struct {
	Holds *store.HoldStore
}

func NewHoldService(holds *store.HoldStore) *HoldService {
	return &HoldService{Holds: holds}
}
