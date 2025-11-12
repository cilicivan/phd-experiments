package main

import (
	"encoding/csv"
	"fmt"
	"io"
	"mime/multipart"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"
)

const (
	totalRequests = 250
	delay         = 100 * time.Millisecond
	url           = "http://localhost:%d/predict"
	hostHeader    = "iot-service"
	filePath      = "images.jpeg"
)

func main() {
	nodeId, _ := strconv.Atoi(os.Args[1])
	clients, _ := strconv.Atoi(os.Args[2])

	ports := []int{30001, 30002, 30003, 30004, 30005, 30006, 30007, 30008, 30009, 30010,
		30011, 30012, 30013, 30014, 30015, 30016, 30017, 30018, 30019, 30020,
		30021, 30022, 30023, 30024, 30025, 30026, 30027, 30028, 30029, 30030}

	var wg sync.WaitGroup

	for i := 1; i <= clients; i++ {
		clientID := i
		wg.Add(1)
		go func() {
			defer wg.Done()
			runClient(nodeId, clientID, ports[nodeId-1])
		}()
		time.Sleep(10 * time.Millisecond)
	}

	wg.Wait()
	fmt.Println("All clients completed.")
}

func runClient(nodeId int, clientId int, port int) {
	clientId += 10
	fileName := fmt.Sprintf("latencies/n%d_c%d.csv", nodeId, clientId)

	file, err := os.Create(fileName)
	if err != nil {
		fmt.Printf("[Client %d] Error creating CSV: %v\n", clientId, err)
		return
	}
	defer file.Close()

	writer := csv.NewWriter(file)
	defer writer.Flush()

	writer.Write([]string{"Request Number", "Latency (ms)"})

	var wg sync.WaitGroup
	client := &http.Client{}

	ticker := time.NewTicker(delay)
	defer ticker.Stop()

	fmt.Printf("[Node %d][Client %d] Starting...\n", nodeId, clientId)

	reqNum := 0

	for range ticker.C {
		reqNum++
		if reqNum > totalRequests {
			break
		}

		wg.Add(1)
		go func(i int) {
			defer wg.Done()

			start := time.Now()

			f, err := os.Open(filePath)
			if err != nil {
				fmt.Printf("[Client %d] Error opening file: %v\n", clientId, err)
				return
			}
			defer f.Close()

			bodyReader, bodyWriter := io.Pipe()
			mpWriter := multipart.NewWriter(bodyWriter)

			go func() {
				defer bodyWriter.Close()
				defer mpWriter.Close()
				part, err := mpWriter.CreateFormFile("file", "images.jpeg")
				if err == nil {
					_, _ = io.Copy(part, f)
				}
			}()

			req, err := http.NewRequest("POST", fmt.Sprintf(url, port), bodyReader)
			if err != nil {
				fmt.Printf("[Client %d] Error creating request: %v\n", clientId, err)
				return
			}

			req.Header.Set("Content-Type", mpWriter.FormDataContentType())
			req.Host = hostHeader

			resp, err := client.Do(req)
			if err != nil {
				fmt.Printf("[Client %d] Request %d failed: %v\n", clientId, i, err)
				return
			}
			resp.Body.Close()

			latency := time.Since(start).Seconds() * 1000
			
			if err != nil || resp.StatusCode != http.StatusOK {
				latency = -1
			}

			latencyStr := fmt.Sprintf("%.2f", latency)

			writer.Write([]string{strconv.Itoa(i), latencyStr})
			writer.Flush()

			//fmt.Printf("[Client %d] Request %d latency: %sms\n", clientId, i, latencyStr)
		}(reqNum)
	}

	wg.Wait()
	fmt.Printf("[Client %d] Done. Results written to %s\n", clientId, fileName)
}
