package pagination

import (
	"encoding/base64"
	"encoding/json"
	"errors"
)

var ErrInvalidCursor = errors.New("invalid cursor")

type Key struct {
	Kind    string `json:"kind"`
	Sort    string `json:"sort"`
	ID      int64  `json:"id"`
	EventID int64  `json:"event_id,omitempty"`
}

func Encode(key Key) string {
	body, _ := json.Marshal(key)
	return base64.RawURLEncoding.EncodeToString(body)
}

func Decode(raw string) (Key, error) {
	var key Key
	body, err := base64.RawURLEncoding.DecodeString(raw)
	if err != nil {
		return key, ErrInvalidCursor
	}
	if err := json.Unmarshal(body, &key); err != nil {
		return key, ErrInvalidCursor
	}
	if key.Kind == "" || key.Sort == "" || key.ID <= 0 {
		return key, ErrInvalidCursor
	}
	if key.Kind == "zone" && key.EventID <= 0 {
		return key, ErrInvalidCursor
	}
	return key, nil
}
