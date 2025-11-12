package main

import (
	"context"
	"crypto/tls"
	"encoding/csv"
	"flag"
	"fmt"
	"io"
	"math/rand"
	"mime/multipart"
	"net"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

type record struct {
	rateRPS   int
	reqID     int64
	phase     string // "warmup" | "measure"
	sched     time.Time
	start     time.Time
	end       time.Time
	latencyMS float64
	status    int
	ok        bool
	err       string
}

// -------- flags --------
var (
	flagURL         = flag.String("url", "http://localhost:31002/predict", "POST endpoint URL")
	flagFile        = flag.String("file", "images.jpeg", "Path to file to upload (form field 'file')")
	flagHost        = flag.String("host", "", "Optional Host header override")
	flagRates       = flag.String("rates", "120,160,200,240", "Comma-separated target rates (rps) to sweep")
	flagWarmup      = flag.Duration("warmup", 60*time.Second, "Warmup duration per rate")
	flagDuration    = flag.Duration("duration", 180*time.Second, "Measurement duration per rate")
	flagTimeout     = flag.Duration("timeout", 30*time.Second, "Per-request timeout")
	flagMaxInflight = flag.Int("maxInflight", 0, "Max in-flight requests (0 = unlimited; scheduler never blocks)")
	flagOut         = flag.String("out", "dataset.csv", "Output CSV file")
	flagHeaders     = flag.String("headers", "", `Extra headers as "Key: Val, Another: X"`)
	flagSeed        = flag.Int64("seed", 0, "RNG seed (0 = time-based)")
)

// -------- utils --------
func parseRates(s string) []int {
	parts := strings.Split(s, ",")
	out := make([]int, 0, len(parts))
	for _, p := range parts {
		p = strings.TrimSpace(p)
		if p == "" {
			continue
		}
		v, err := strconv.Atoi(p)
		if err != nil || v <= 0 {
			panic(fmt.Errorf("invalid rate %q", p))
		}
		out = append(out, v)
	}
	sort.Ints(out)
	return out
}

func parseHeaders(s string) map[string]string {
	h := map[string]string{}
	if strings.TrimSpace(s) == "" {
		return h
	}
	for _, part := range strings.Split(s, ",") {
		p := strings.TrimSpace(part)
		if p == "" {
			continue
		}
		kv := strings.SplitN(p, ":", 2)
		if len(kv) != 2 {
			continue
		}
		k := strings.TrimSpace(kv[0])
		v := strings.TrimSpace(kv[1])
		if k != "" {
			h[k] = v
		}
	}
	return h
}

func errString(err error) string {
	if err == nil {
		return ""
	}
	return err.Error()
}

// -------- HTTP multipart POST --------
func doPOST(ctx context.Context, client *http.Client, url, host, filePath string, extra map[string]string) (status int, err error) {
	// stream file with multipart via io.Pipe
	bodyReader, bodyWriter := io.Pipe()
	mp := multipart.NewWriter(bodyWriter)

	go func() {
		defer bodyWriter.Close()
		defer mp.Close()

		part, perr := mp.CreateFormFile("file", "upload")
		if perr != nil {
			_ = bodyWriter.CloseWithError(perr)
			return
		}
		f, ferr := os.Open(filePath)
		if ferr != nil {
			_ = bodyWriter.CloseWithError(ferr)
			return
		}
		_, _ = io.Copy(part, f)
		_ = f.Close()
	}()

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, url, bodyReader)
	if err != nil {
		return 0, err
	}
	req.Header.Set("Content-Type", mp.FormDataContentType())
	for k, v := range extra {
		req.Header.Set(k, v)
	}
	if host != "" {
		req.Host = host
	}

	resp, err := client.Do(req)
	if err != nil {
		return 0, err
	}
	io.Copy(io.Discard, resp.Body)
	resp.Body.Close()
	return resp.StatusCode, nil
}

// -------- Poisson phase (one rate) --------
// Inter-arrival times are exponential with mean 1/rps.
// Scheduler sleeps for each sampled Δ and launches a worker goroutine.
// Scheduler NEVER blocks on concurrency limits; workers may block if -maxInflight>0.
func runPhasePoisson(
	ctx context.Context,
	rps int,
	warmup, measure time.Duration,
	client *http.Client,
	url, host, filePath string,
	extraHdrs map[string]string,
	maxInflight int,
	recCh chan<- record,
	idGen *int64,
) {
	fmt.Printf("== %d rps (Poisson): warmup %s + measure %s ==\n", rps, warmup, measure)

	start := time.Now()
	end := start.Add(warmup + measure)

	var sem chan struct{}
	if maxInflight > 0 {
		sem = make(chan struct{}, maxInflight)
	}

	var wg sync.WaitGroup
	var launchedMeasure int64

	launch := func(sched time.Time) {
		if sem != nil {
			sem <- struct{}{}
			wg.Add(1)
			go func(s time.Time) {
				defer wg.Done()
				defer func() { <-sem }()
				reqID := atomic.AddInt64(idGen, 1)

				phase := "warmup"
				if s.Sub(start) >= warmup {
					phase = "measure"
					atomic.AddInt64(&launchedMeasure, 1)
				}

				reqCtx, cancel := context.WithTimeout(ctx, *flagTimeout)
				startReq := time.Now()
				status, err := doPOST(reqCtx, client, url, host, filePath, extraHdrs)
				cancel()
				endReq := time.Now()

				ok := err == nil && status >= 200 && status < 400
				latMS := endReq.Sub(startReq).Seconds() * 1000

				recCh <- record{
					rateRPS:   rps,
					reqID:     reqID,
					phase:     phase,
					sched:     s,
					start:     startReq,
					end:       endReq,
					latencyMS: latMS,
					status:    status,
					ok:        ok,
					err:       errString(err),
				}
			}(sched)
			return
		}

		// unlimited in-flight
		wg.Add(1)
		go func(s time.Time) {
			defer wg.Done()
			reqID := atomic.AddInt64(idGen, 1)
			phase := "warmup"
			if s.Sub(start) >= warmup {
				phase = "measure"
				atomic.AddInt64(&launchedMeasure, 1)
			}
			reqCtx, cancel := context.WithTimeout(ctx, *flagTimeout)
			startReq := time.Now()
			status, err := doPOST(reqCtx, client, url, host, filePath, extraHdrs)
			cancel()
			endReq := time.Now()

			ok := err == nil && status >= 200 && status < 400
			latMS := endReq.Sub(startReq).Seconds() * 1000

			recCh <- record{
				rateRPS:   rps,
				reqID:     reqID,
				phase:     phase,
				sched:     s,
				start:     startReq,
				end:       endReq,
				latencyMS: latMS,
				status:    status,
				ok:        ok,
				err:       errString(err),
			}
		}(sched)
	}

	now := time.Now()
	for now.Before(end) {
		// sample exponential inter-arrival: mean 1/rps seconds
		// rand.ExpFloat64() has mean 1.0, so scale by 1/rps
		d := time.Duration(rand.ExpFloat64() * (float64(time.Second) / float64(rps)))
		time.Sleep(d)
		sched := time.Now()
		launch(sched)
		now = time.Now()
	}

	wg.Wait()
	ach := float64(atomic.LoadInt64(&launchedMeasure)) / measure.Seconds()
	fmt.Printf("target=%d rps, achieved=%.2f rps (measure window)\n", rps, ach)
}

func main() {
	flag.Parse()
	if *flagSeed == 0 {
		rand.Seed(time.Now().UnixNano())
	} else {
		rand.Seed(*flagSeed)
	}

	rates := parseRates(*flagRates)
	if len(rates) == 0 {
		fmt.Println("no rates provided")
		return
	}

	// HTTP client tuned for load gen
	transport := &http.Transport{
		Proxy:                 http.ProxyFromEnvironment,
		MaxIdleConns:          1000,
		MaxIdleConnsPerHost:   1000,
		MaxConnsPerHost:       0, // unlimited
		IdleConnTimeout:       90 * time.Second,
		DisableCompression:    false,
		DisableKeepAlives:     false,
		ExpectContinueTimeout: 0,
		TLSClientConfig:       &tls.Config{InsecureSkipVerify: true}, // OK for testing/self-signed
		DialContext: (&net.Dialer{
			Timeout:   5 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
	}
	client := &http.Client{
		Transport: transport,
		Timeout:   *flagTimeout,
	}

	// CSV
	out, err := os.Create(*flagOut)
	if err != nil {
		panic(err)
	}
	defer out.Close()
	w := csv.NewWriter(out)
	defer w.Flush()

	w.Write([]string{
		"rate_rps",
		"req_id",
		"phase",
		"sched_unix_ms",
		"start_unix_ms",
		"end_unix_ms",
		"latency_ms",
		"http_status",
		"ok",
		"error",
	})

	extraHdrs := parseHeaders(*flagHeaders)
	recCh := make(chan record, 4096)
	var idGen int64

	// writer goroutine
	var wgWriter sync.WaitGroup
	wgWriter.Add(1)
	go func() {
		defer wgWriter.Done()
		count := 0
		for r := range recCh {
			w.Write([]string{
				strconv.Itoa(r.rateRPS),
				strconv.FormatInt(r.reqID, 10),
				r.phase,
				strconv.FormatInt(r.sched.UnixMilli(), 10),
				strconv.FormatInt(r.start.UnixMilli(), 10),
				strconv.FormatInt(r.end.UnixMilli(), 10),
				fmt.Sprintf("%.3f", r.latencyMS),
				strconv.Itoa(r.status),
				strconv.FormatBool(r.ok),
				r.err,
			})
			count++
			if count%200 == 0 {
				w.Flush()
			}
		}
		w.Flush()
	}()

	ctx := context.Background()
	for _, rps := range rates {
		runPhasePoisson(ctx, rps, *flagWarmup, *flagDuration, client, *flagURL, *flagHost, *flagFile, extraHdrs, *flagMaxInflight, recCh, &idGen)
	}
	close(recCh)
	wgWriter.Wait()

	fmt.Printf("done. wrote %s\n", *flagOut)
}
