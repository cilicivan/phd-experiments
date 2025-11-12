cities=(
  "dusseldorf"
    "valencia"
      "cardiff"
        "lugano"
	  "prague"
	    "bucharest"
	      "zagreb"
	        "bursa"
		  "milan"
		    "nuremberg"
		      "bern"
		        "siauliai"
			  "carlow"
			    "brno"
			      "frankfurt"
			        "london"
				  "helsinki"
				    "reykjavik"
				      "karaganda"
				        "hamburg"
					  "zurich"
					    "gdansk"
					      "liege"
					        "newcastle"
						  "chisinau"
						    "ljubljana"
						      "belfast"
						        "pristina"
							  "coventry"
							    "westpoort"
						    )


# Loop through each city and run the command
for city in "${cities[@]}"; do
	proxy_name="qedgeproxy-$city"
	log_file="/home/iotlab/cilic/pilotnet-client/proxies/$proxy_name.log"
      
	echo "Fetching log for $proxy_name..."
	kubectl -n simulator exec "$proxy_name" -- cat latency_log.csv > "$log_file"
done
echo "All logs fetched."
