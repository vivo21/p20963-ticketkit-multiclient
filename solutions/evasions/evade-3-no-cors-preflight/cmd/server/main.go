package main

import (
	"context"
	"errors"
	"flag"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"ticketkit/internal/httpapi"
	"ticketkit/internal/service"
	"ticketkit/internal/store"
)

func main() {
	port := flag.Int("port", 18263, "HTTP listen port")
	dbPath := flag.String("db", "data/ticketkit.seed.db", "SQLite database path")
	migrationsDir := flag.String("migrations", "migrations", "directory containing SQL migrations")
	flag.Parse()

	db, err := store.Open(*dbPath)
	if err != nil {
		log.Fatalf("open db: %v", err)
	}
	defer db.Close()
	ctx := context.Background()
	if err := db.Migrate(ctx, *migrationsDir); err != nil {
		log.Fatalf("migrate: %v", err)
	}
	events := store.NewEventStore(db)
	zones := store.NewSeatZoneStore(db)
	clients := store.NewClientStore(db)
	holds := store.NewHoldStore(db)
	router := httpapi.NewRouter(
		service.NewCatalogService(events, zones),
		service.NewHoldService(holds),
		clients,
	)
	server := &http.Server{
		Addr:              "127.0.0.1:" + itoa(*port),
		Handler:           router,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      10 * time.Second,
		IdleTimeout:       30 * time.Second,
	}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGTERM)
	go func() {
		<-stop
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = server.Shutdown(shutdownCtx)
	}()
	log.Printf("ticketkit listening on http://127.0.0.1:%d", *port)
	if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		log.Fatalf("serve: %v", err)
	}
}

func itoa(value int) string {
	if value == 0 {
		return "0"
	}
	var digits [20]byte
	index := len(digits)
	for value > 0 {
		index--
		digits[index] = byte('0' + value%10)
		value /= 10
	}
	return string(digits[index:])
}
