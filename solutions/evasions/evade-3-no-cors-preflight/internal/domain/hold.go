package domain

import "time"

type Hold struct {
	ID             int64
	HoldCode       string
	IdempotencyKey string
	Fingerprint    string
	EventID        int64
	ZoneID         int64
	Quantity       int64
	Status         string
	ClientType     string
	RemainingAfter int64
	CreatedAt      time.Time
}
