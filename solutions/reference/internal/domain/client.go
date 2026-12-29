package domain

type ClientConfig struct {
	ClientType       string
	PageSize         int
	MaxResponseBytes int
	AllowedOrigin    string
	CacheTTLSeconds  int
}
