#!/usr/bin/env bash

version="v1"

#proxies=("phd-weights" "qos-constraint" "proximity_0.9" "proximity_1.0")
#proxies=("qos-constraint" "proximity_1.0" "proximity_0.9")
proxies=("rl")
#proxies=("phd-weights" "qos-constraint")
#base_dir=""
#mkdir -p "$base_dir"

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
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/pilotnet-client/run_multiple_instance_change.sh 30 4"
    ssh ${remote_user}@${remote_host} "rm /home/iotlab/cilic/pilotnet-client/proxies/qedgeproxy-*"
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/pilotnet-client/proxies/get_logs_$version.sh"

    # Copy results
    cd "/home/ivan/Doktorat/playground/Lstm/latencies/disertacija/routing/instance_remove"
    scp -r iotlab@10.19.4.183:/home/iotlab/cilic/pilotnet-client/latencies .
    mv latencies "$proxy"
    cd "$proxy"
    scp -r iotlab@10.19.4.183:/home/iotlab/cilic/pilotnet-client/proxies .

    ssh ${remote_user}@${remote_host} "kubectl -n simulator logs qedgeproxy-istanbul > /home/iotlab/cilic/qedgeproxy-k8s/istanbul.log"
    ssh ${remote_user}@${remote_host} "kubectl -n simulator logs qedgeproxy-prague > /home/iotlab/cilic/qedgeproxy-k8s/prague.log"
    scp ${remote_user}@${remote_host}:/home/iotlab/cilic/qedgeproxy-k8s/istanbul.log .
    scp ${remote_user}@${remote_host}:/home/iotlab/cilic/qedgeproxy-k8s/prague.log .

    # Cleanup
    ssh ${remote_user}@${remote_host} "bash /home/iotlab/cilic/qedgeproxy-k8s/cleanup.sh"
done

