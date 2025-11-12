import os
import re
import csv
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter
import numpy as np

# --------- Inputs ---------
parent_directory = '../europe_10_v1/30-4/'
folders = {
    "proxy-mity 1.0": parent_directory + "proximity_1.0/proxies",
    "proxy-mity 0.9": parent_directory + "proximity_0.9/proxies",
    "Dec-SARSA":        parent_directory + "dec-sarsa/proxies",   
    "QEdgeProxy":     parent_directory + "qedgeproxy/proxies",
}

# --------- Config ---------
TARGET_FILE = "qedgeproxy-palermo.log"   # process only this file
ANNOTATE_VALUES = True
os.makedirs("plots", exist_ok=True)

# --------- Count requests per instance ---------
setup_instance_counts = {}

for label, path in folders.items():
    instance_counter = Counter()
    filepath = os.path.join(path, TARGET_FILE)

    if not os.path.isfile(filepath):
        print(f"[WARN] Missing file for {label}: {filepath}")
        setup_instance_counts[label] = instance_counter
        continue

    with open(filepath, "r") as file:
        reader = csv.reader(file)
        for row in reader:
            if len(row) >= 2:
                instance = row[1].strip()
                if instance:
                    instance_counter[instance] += 1

    setup_instance_counts[label] = instance_counter

# --------- Natural sort for instance IDs (i1, i2, ..., i10) ---------
def natural_key(text):
    # Split into text/number chunks; number chunks become ints for numeric sort
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(text))]

# Collect all instances from all setups
all_instances = sorted(
    set().union(*[set(c.keys()) for c in setup_instance_counts.values()]) if setup_instance_counts else set(),
    key=natural_key
)

# --------- Convert to DataFrame ---------
df_counts = pd.DataFrame(setup_instance_counts).fillna(0).astype(int)
df_counts = df_counts.reindex(index=all_instances)
df_counts = df_counts.reindex(columns=list(folders.keys()))
df_counts.index = pd.CategoricalIndex(df_counts.index, categories=all_instances, ordered=True)

# --------- Compute weights (percentage per strategy) ---------
df_weights = df_counts.div(df_counts.sum(axis=0), axis=1) * 100

# --------- Print weights to console ---------
print("\n===== Request Distribution Weights (% of total per strategy) =====")
print(df_weights.round(2).to_string())
print("==================================================================\n")

# --------- Plot: Percentage Heatmap ---------
plt.figure(figsize=(8, max(6, 0.3 * len(df_weights))))
ax = sns.heatmap(
    df_weights,
    annot=ANNOTATE_VALUES,
    fmt=".1f",
    cmap="Blues",
    linewidths=0.2,
    linecolor="white",
    cbar_kws={'label': 'Request Share (%)'}
)

# ✅ Center y-tick labels
ax.set_yticks(np.arange(len(all_instances)) + 0.5)
ax.set_yticklabels(all_instances, rotation=0)

plt.xlabel("Strategy")
plt.ylabel("Instance")
plt.tight_layout()
plt.savefig('plots/request_weights_palermo.pdf', format='pdf', bbox_inches='tight')
plt.show()

print("✅ Saved to: plots/request_weights_single_proxy.pdf")
