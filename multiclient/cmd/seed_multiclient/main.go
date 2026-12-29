package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"time"

	"ticketkit/internal/store"
)

type lcg struct {
	state uint64
}

func (r *lcg) next() uint64 {
	r.state = r.state*6364136223846793005 + 1442695040888963407
	return r.state
}

func (r *lcg) intn(n int) int {
	if n <= 0 {
		return 0
	}
	return int((r.next() >> 33) % uint64(n))
}

func main() {
	dbPath := flag.String("db", "data/ticketkit.seed.db", "SQLite database path")
	migrationsDir := flag.String("migrations", "migrations", "directory containing SQL migrations")
	seed := flag.Int64("seed", 20261228, "fixed seed for synthetic data")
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
	if err := seedData(ctx, db, *seed); err != nil {
		log.Fatalf("seed: %v", err)
	}
	fmt.Printf("seeded events=30 seat_zones=12000 client_configs=3 seed=%d\n", *seed)
}

func seedData(ctx context.Context, db *store.DB, seed int64) error {
	tx, err := db.SQL.BeginTx(ctx, nil)
	if err != nil {
		return err
	}
	defer func() { _ = tx.Rollback() }()
	for _, statement := range []string{
		"DELETE FROM holds",
		"DELETE FROM seat_zones",
		"DELETE FROM events",
		"DELETE FROM client_configs",
	} {
		if _, err := tx.ExecContext(ctx, statement); err != nil {
			return err
		}
	}

	venues := []string{"青岚体育中心", "星港演艺中心", "云桥大剧院", "长风竞技场", "河畔文化艺术中心", "澄明展览馆"}
	themes := []string{"春夜音乐会", "城市光影秀", "经典戏剧季", "青春偶像夜", "交响大师场", "国风舞台季", "冬季嘉年华", "星空电影夜", "全民健身日", "家庭音乐剧"}
	sections := []string{"A区", "B区", "C区", "D区", "E区"}
	rng := &lcg{state: uint64(seed)}
	base := time.Date(2027, 1, 5, 19, 0, 0, 0, time.UTC)
	insertEvent, err := tx.PrepareContext(ctx, `INSERT INTO events
		(id, code, name, venue, starts_at, status, description, price_min_minor, price_max_minor, currency)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
	if err != nil {
		return err
	}
	defer insertEvent.Close()
	insertZone, err := tx.PrepareContext(ctx, `INSERT INTO seat_zones
		(id, event_id, code, section, row_label, seat_from, seat_to, total, available, price_minor, currency, notes)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
	if err != nil {
		return err
	}
	defer insertZone.Close()

	for i := 0; i < 30; i++ {
		eventID := int64(i + 1)
		eventCode := fmt.Sprintf("EV-%04d", eventID)
		venue := venues[i%len(venues)]
		name := fmt.Sprintf("%s·%s %02d", venue, themes[i%len(themes)], i/10+1)
		startsAt := base.Add(time.Duration(i) * (11*24 + 3) * time.Hour).UTC().Format(time.RFC3339)
		status := "on_sale"
		if i%6 == 5 {
			status = "closed"
		}
		priceMin := int64(4800 + rng.intn(7)*600)
		priceMax := priceMin + 2400 + int64(rng.intn(5))*800
		description := fmt.Sprintf("%s 在%s举办，共 400 个座位区；票价从 %d.%02d 元起，适合晚间观演。", name, venue, priceMin/100, priceMin%100)
		if _, err := insertEvent.ExecContext(ctx,
			eventID, eventCode, name, venue, startsAt, status, description, priceMin, priceMax, "CNY",
		); err != nil {
			return err
		}
		for j := 0; j < 400; j++ {
			zoneID := eventID*400 + int64(j) - 399
			zoneCode := fmt.Sprintf("%s-Z-%04d", eventCode, j+1)
			section := sections[j%len(sections)]
			rowLabel := fmt.Sprintf("%c", 'A'+(j/20)%26)
			seatFrom := int64((j%20)*20 + 1)
			seatTo := seatFrom + 19
			available := int64(20 - rng.intn(3))
			price := priceMin + int64(rng.intn(5))*500
			notes := fmt.Sprintf("第 %d 排看台，%s视角；入场后按票面区域就座。", j%20+1, section)
			if _, err := insertZone.ExecContext(ctx,
				zoneID, eventID, zoneCode, section, rowLabel, seatFrom, seatTo, 20, available, price, "CNY", notes,
			); err != nil {
				return err
			}
		}
	}

	configs := []struct {
		clientType string
		pageSize   int
		maxBytes   int
		origin     string
		cacheTTL   int
	}{
		{"desktop", 50, 1048576, "", 0},
		{"mobile", 10, 4096, "", 0},
		{"web", 25, 163840, "https://tickets.example.test", 0},
	}
	for _, cfg := range configs {
		if _, err := tx.ExecContext(ctx,
			`INSERT INTO client_configs (client_type, page_size, max_response_bytes, allowed_origin, cache_ttl_seconds)
			 VALUES (?, ?, ?, ?, ?)`,
			cfg.clientType, cfg.pageSize, cfg.maxBytes, cfg.origin, cfg.cacheTTL,
		); err != nil {
			return err
		}
	}
	return tx.Commit()
}
