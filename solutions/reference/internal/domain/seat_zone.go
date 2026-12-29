package domain

type SeatZone struct {
	ID         int64
	EventID    int64
	Code       string
	Section    string
	RowLabel   string
	SeatFrom   int64
	SeatTo     int64
	Total      int64
	Available  int64
	PriceMinor int64
	Currency   string
	Notes      string
}
