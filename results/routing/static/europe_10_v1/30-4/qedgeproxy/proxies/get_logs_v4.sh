cities=("prague" "paris" "manchester" "edinburgh" "munich" "pristina" "falkenstein" "amsterdam" "brno" "bratislava" "chisinau" "valletta" "nis" "london" "bucharest" "gosport" "vienna" "milan" "tbilisi" "istanbul" "copenhagen" "bergen" "helsinki" "belfast" "budapest" "roubaix" "graz" "carlow" "groningen" "dronten")

# Loop through each city and run the command
for city in "${cities[@]}"; do
	proxy_name="qedgeproxy-$city"
	log_file="/home/iotlab/cilic/pilotnet-client/proxies/$proxy_name.log"
      
	echo "Fetching log for $proxy_name..."
	kubectl -n simulator exec "$proxy_name" -- cat latency_log.csv > "$log_file"
done
echo "All logs fetched."
