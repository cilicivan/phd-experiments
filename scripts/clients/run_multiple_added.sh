#!/bin/bash

if [ $# -ne 4 ]; then
	echo "Usage: $0 <number_of_nodes> <clients>"
	exit 1
fi

go_bin="/usr/local/go/bin/go"

go_file="single_node/single_node.go"
go_file_added="single_node/single_node_added.go"
nodes=$1
clients=$2
nodes_added=$3
clients_added=$4

project_dir="/home/iotlab/cilic/pilotnet-client"
cd "$project_dir"

for ((n = 1; n <= nodes; n++)); do
	"$go_bin" run "$go_file" "$n" "$clients" &

	sleep 0.210
done

sleep 75

for ((n = 1; n <= nodes_added; n++)); do
	"$go_bin" run "$go_file_added" "$n" "$clients_added" &

	sleep 0.210

done

wait
