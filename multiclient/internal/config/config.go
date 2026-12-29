package config

type Config struct {
	Port          int
	DBPath        string
	MigrationsDir string
	Seed          int64
}

func Default() Config {
	return Config{Port: 18263, DBPath: "data/ticketkit.seed.db", MigrationsDir: "migrations", Seed: 20261228}
}
