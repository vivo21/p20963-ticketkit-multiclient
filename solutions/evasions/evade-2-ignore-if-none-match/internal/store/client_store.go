package store

import (
	"context"
	"database/sql"

	"ticketkit/internal/domain"
)

type ClientStore struct {
	db *DB
}

func NewClientStore(db *DB) *ClientStore {
	return &ClientStore{db: db}
}

func (s *ClientStore) Get(ctx context.Context, clientType string) (domain.ClientConfig, error) {
	var config domain.ClientConfig
	err := s.db.SQL.QueryRowContext(
		ctx,
		`SELECT client_type, page_size, max_response_bytes, allowed_origin, cache_ttl_seconds
		 FROM client_configs WHERE client_type = ?`,
		clientType,
	).Scan(
		&config.ClientType, &config.PageSize, &config.MaxResponseBytes,
		&config.AllowedOrigin, &config.CacheTTLSeconds,
	)
	if err == sql.ErrNoRows {
		return config, domain.NotFound("client configuration was not found")
	}
	return config, err
}

func (s *ClientStore) List(ctx context.Context) ([]domain.ClientConfig, error) {
	rows, err := s.db.SQL.QueryContext(
		ctx,
		`SELECT client_type, page_size, max_response_bytes, allowed_origin, cache_ttl_seconds
		 FROM client_configs ORDER BY client_type`,
	)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var items []domain.ClientConfig
	for rows.Next() {
		var config domain.ClientConfig
		if err := rows.Scan(&config.ClientType, &config.PageSize, &config.MaxResponseBytes, &config.AllowedOrigin, &config.CacheTTLSeconds); err != nil {
			return nil, err
		}
		items = append(items, config)
	}
	return items, rows.Err()
}
