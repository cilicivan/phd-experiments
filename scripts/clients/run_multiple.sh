#!/bin/bash

if [ $# -ne 2 ]; then
	echo "Usage: $0 <number_of_nodes> <clients>"
	exit 1
fi

go_bin="/usr/local/go/bin/go"
go_file="single_node/single_node.go"
nodes=$1
clients=$2

project_dir="/home/iotlab/cilic/pilotnet-client"
cd "$project_dir"

for ((n = 1; n <= nodes; n++)); do
	"$go_bin" run "$go_file" "$n" "$clients" &

	sleep 0.210
done

wait
