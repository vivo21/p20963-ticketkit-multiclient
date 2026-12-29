package domain

import "time"

type Event struct {
	ID             int64
	Code           string
	Name           string
	Venue          string
	StartsAt       time.Time
	Status         string
	Description    string
	PriceMinMinor  int64
	PriceMaxMinor  int64
	Currency       string
	SeatZoneCount  int64
	AvailableSeats int64
}
