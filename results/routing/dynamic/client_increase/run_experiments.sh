#!/usr/bin/env bash

version="v1"

#proxies=("phd-weights" "rl" "proximity_0.9" "proximity_1.0")
proxies=("rl" "proximity_0.9" "proximity_1.0")
#proxies=("rl")
#proxies=("phd-weights" "qos-constraint")
#base_dir=""
#mkdir -p "$base_dir"

base_dir="30-2-15-2_2000"
mkdir -p "$base_dir"

remote_user="iotlab"
remote_host="10.19.4.183"

for proxy in "${proxies[@]}"; do
    echo ">>> Processing proxy: $proxy"

    # Run Gradle with proxy as argument
    cd /home/ivan/Doktorat/git/cc-sim
    ./gradlew run --args="configs/europe_30_$version/ $proxy"

    echo "experiment deployed"
    sleep 30s

    # Run clients
    ssh ${remote_user}@${remote_host} "rm /home/iotlab/cilic/pilotnet-client/latencies/*"
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/pilotnet-client/run_multiple_added_2000.sh 30 2 15 2"
    ssh ${remote_user}@${remote_host} "rm /home/iotlab/cilic/pilotnet-client/proxies/qedgeproxy-*"
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/pilotnet-client/proxies/get_logs_$version.sh"

    # Copy results
    cd "/home/ivan/Doktorat/playground/Lstm/latencies/disertacija/routing/client_increase/$base_dir"
    scp -r iotlab@10.19.4.183:/home/iotlab/cilic/pilotnet-client/latencies .
    mv latencies "$proxy"
    cd "$proxy"
    scp -r iotlab@10.19.4.183:/home/iotlab/cilic/pilotnet-client/proxies .

    ssh ${remote_user}@${remote_host} "kubectl -n simulator logs qedgeproxy-antwerp > /home/iotlab/cilic/qedgeproxy-k8s/antwerp.log"
    ssh ${remote_user}@${remote_host} "kubectl -n simulator logs qedgeproxy-palermo > /home/iotlab/cilic/qedgeproxy-k8s/palermo.log"
    scp ${remote_user}@${remote_host}:/home/iotlab/cilic/qedgeproxy-k8s/antwerp.log .
    scp ${remote_user}@${remote_host}:/home/iotlab/cilic/qedgeproxy-k8s/palermo.log .

    # Cleanup
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/qedgeproxy-k8s/cleanup.sh"
done

