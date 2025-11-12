cities=("amsterdam" "brno" "liege" "zurich" "ljubljana" "nis" "ankara" "bern" "ktis" "copenhagen" "cardiff" "bratislava" "prague" "thehague" "warsaw" "barcelona" "paris" "lugano" "nuremberg" "valletta" "frankfurt" "valencia" "tbilisi" "maidstone" "basel" "geneva" "bristol" "athens" "tallinn" "rome")


# Loop through each city and run the command
for city in "${cities[@]}"; do
	proxy_name="qedgeproxy-$city"
	log_file="/home/iotlab/cilic/pilotnet-client/proxies/$proxy_name.log"
      
	echo "Fetching log for $proxy_name..."
	kubectl -n simulator exec "$proxy_name" -- cat latency_log.csv > "$log_file"
done
echo "All logs fetched."
