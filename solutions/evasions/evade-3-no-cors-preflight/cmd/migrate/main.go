package main

import (
	"context"
	"flag"
	"fmt"
	"log"

	"ticketkit/internal/store"
)

func main() {
	dbPath := flag.String("db", "data/ticketkit.seed.db", "SQLite database path")
	migrationsDir := flag.String("migrations", "migrations", "directory containing SQL migrations")
	flag.Parse()
	db, err := store.Open(*dbPath)
	if err != nil {
		log.Fatalf("open db: %v", err)
	}
	defer db.Close()
	if err := db.Migrate(context.Background(), *migrationsDir); err != nil {
		log.Fatalf("migrate: %v", err)
	}
	fmt.Println("migrations applied")
}
