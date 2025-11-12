import os
import re
import csv
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter

# --------- Inputs: label -> folder path ---------
parent_directory = '../europe_10_v1/30-4/' 
folders = {
    "proxy-mity 1.0": parent_directory + "proximity_1.0/proxies",
    "proxy-mity 0.9": parent_directory + "proximity_0.9/proxies",
    "Dec-SARSA":        parent_directory + "dec-sarsa/proxies",
    "QEdgeProxy":     parent_directory + "qedgeproxy/proxies",
}

# --------- Config ---------
ANNOTATE_VALUES = True
RATE_DIVISOR = 100  # divide count by this to get requests per second
os.makedirs("plots", exist_ok=True)

# --------- Collect counts ---------
setup_instance_counts = {}

for label, path in folders.items():
    instance_counter = Counter()
    if not os.path.isdir(path):
        print(f"[WARN] Missing folder: {path}")
        setup_instance_counts[label] = instance_counter
        continue

    for filename in os.listdir(path):
        if not (filename.endswith(".csv") or filename.endswith(".log")):
            continue
        filepath = os.path.join(path, filename)
        try:
            with open(filepath, "r") as file:
                reader = csv.reader(file)
                for i, row in enumerate(reader):
                    if len(row) >= 2:
                        instance = row[1].strip()
                        if instance:
                            instance_counter[instance] += 1
        except Exception as e:
            print(f"[WARN] Failed to read {filepath}: {e}")

    setup_instance_counts[label] = instance_counter

# --------- Natural sort for instance IDs (i1, i2, ..., i10) ---------
def natural_key(text):
    # Split into text/number chunks; number chunks become ints for numeric sort
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(text))]

# All instances (union across setups), naturally ordered
all_instances = sorted(
    set().union(*[set(c.keys()) for c in setup_instance_counts.values()]) if setup_instance_counts else set(),
    key=natural_key
)

# --------- Build DataFrame (counts) ---------
df_counts = pd.DataFrame(setup_instance_counts).fillna(0).astype(int)

# Lock row order (natural) and column order (same as folders dict)
df_counts = df_counts.reindex(index=all_instances)
df_counts = df_counts.reindex(columns=list(folders.keys()))

# Optional: make index an ordered Categorical to prevent accidental resorting
df_counts.index = pd.CategoricalIndex(df_counts.index, categories=all_instances, ordered=True)

# --------- Compute Request Rate (req/s) ---------
df_rate = df_counts.astype(float) / float(RATE_DIVISOR)

# --------- Plot: Request Rate Heatmap (centered y-ticks) ---------
plt.figure(figsize=(8, max(6, 0.3 * max(1, len(df_counts)))))
ax = sns.heatmap(
    df_rate,
    annot=ANNOTATE_VALUES,
    fmt=".2f",
    cmap="Blues",
    cbar_kws={'label': 'Request Rate (req/s)'},
    linewidths=0.2,
    linecolor="white"
)

# Center y-tick labels on each row
ax.set_yticks(np.arange(len(all_instances)) + 0.5)
ax.set_yticklabels(all_instances, rotation=0)

plt.xlabel("Strategy")
plt.ylabel("Instance")
plt.tight_layout()
plt.savefig('plots/request_rate_heatmap.pdf', format='pdf', bbox_inches='tight')
plt.show()
print("✅ Saved to: plots/request_rate_heatmap.pdf")
