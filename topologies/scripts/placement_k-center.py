import pandas as pd
import numpy as np

# --- Parameters ---
k = 10  # Number of instances to place
latency_file = "latency_matrix_europe_v1.csv"

# --- Step 1: Load latency matrix ---
latency_df = pd.read_csv(latency_file, index_col=0)

# Ensure symmetry (optional but recommended)
latency_df = (latency_df + latency_df.T) / 2

# --- Step 2: Greedy K-Center Heuristic ---
def greedy_k_center(latency_df, k):
    nodes = list(latency_df.index)
    dist_matrix = latency_df.to_numpy()
    n = len(nodes)

    selected = [np.random.choice(n)]  # Start with one random node
    remaining = set(range(n)) - set(selected)

    while len(selected) < k:
        # For each unselected node, find its min dist to current instance set
        min_dists = [min(dist_matrix[i][j] for j in selected) for i in remaining]
        next_node = list(remaining)[np.argmax(min_dists)]
        selected.append(next_node)
        remaining.remove(next_node)

    return [nodes[i] for i in selected]

# --- Step 3: Assign each node to nearest instance ---
def assign_nodes_to_instances(latency_df, instances):
    assignments = {}
    for node in latency_df.index:
        nearest = min(instances, key=lambda inst: latency_df.at[node, inst])
        assignments[node] = nearest
    return assignments

# --- Run ---
instances = greedy_k_center(latency_df, k=k)
assignments = assign_nodes_to_instances(latency_df, instances)

# --- Output ---
print("Selected instance locations:")
for inst in instances:
    print(f" - {inst}")

print("\nNode → Nearest Instance Assignment:")
for node, inst in assignments.items():
    print(f"{node} → {inst} (latency: {latency_df.at[node, inst]:.1f} ms)")
