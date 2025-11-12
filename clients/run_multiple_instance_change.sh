#!/bin/bash

if [ $# -ne 2 ]; then
	echo "Usage: $0 <number_of_nodes> <clients>"
	exit 1
fi

go_bin="/usr/local/go/bin/go"
project_dir="/home/iotlab/cilic/pilotnet-client"
cd "$project_dir"

go_file="single_node/single_node.go"
nodes=$1
clients=$2

for ((n = 1; n <= nodes; n++)); do
	"$go_bin" run "$go_file" "$n" "$clients" &

	sleep 0.210
done

sleep 75

#kubectl -n simulator delete pod i3 &
#kubectl -n simulator delete pod i4 &
#kubectl -n simulator delete pod i7 &
kubectl -n simulator delete pod i10 &

wait
