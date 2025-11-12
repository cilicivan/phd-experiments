#cities=("prague" "paris" "manchester" "edinburgh" "munich" "pristina" "falkenstein" "amsterdam" "brno" "bratislava" "chisinau" "valletta" "nis" "london" "bucharest" "gosport" "vienna" "milan" "tbilisi" "istanbul" "copenhagen" "bergen" "helsinki" "belfast" "budapest" "roubaix" "graz" "carlow" "groningen" "dronten")
#cities=("manchester" "bern" "milan" "bergen" "gdansk" "warsaw" "valletta" "bursa" "oslo" "ljubljana" "chisinau" "nis" "gothenburg" "venice" "gosport" "thessaloniki" "zurich" "edinburgh" "luxembourg" "ankara" "geneva" "tallinn" "maidstone" "munich" "kiev" "cheltenham" "london" "antwerp" "roubaix" "karaganda")
cities=("westpoort" "madrid" "kiev" "brussels" "bratislava" "dusseldorf" "gdansk" "geneva" "bristol" "nuremberg" "ankara" "newcastle" "prague" "lisbon" "barcelona" "istanbul" "frankfurt" "antwerp" "rome" "zagreb" "helsinki" "frosinone" "basel" "groningen" "palermo" "manchester" "gothenburg" "luxembourg" "paris" "athens")

# Loop through each city and run the command
for city in "${cities[@]}"; do
	proxy_name="qedgeproxy-$city"
	log_file="/home/iotlab/cilic/pilotnet-client/proxies/$proxy_name.log"
      
	echo "Fetching log for $proxy_name..."
	kubectl -n simulator exec "$proxy_name" -- cat latency_log.csv > "$log_file"
done
echo "All logs fetched."
