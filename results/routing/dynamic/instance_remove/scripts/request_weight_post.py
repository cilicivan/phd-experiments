import os
import re
import csv
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter

# --------- Inputs ---------
folders = {
    "proxy-mity 1.0": "../proximity_1.0/proxies",
    "proxy-mity 0.9": "../proximity_0.9/proxies",
    "Dec-SARSA":        "../dec-sarsa/proxies",
    "QEdgeProxy":     "../qedgeproxy/proxies",
}

# --------- Config ---------
TARGET_FILE = "qedgeproxy-istanbul.log"
ANNOTATE_VALUES = True
os.makedirs("plots", exist_ok=True)

# --------- Natural sort helper ---------
def natural_key(text):
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(text))]

# --------- Count requests per instance (only after line 3000) ---------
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
        for n, row in enumerate(reader, start=1):
            if n < 3120:
                continue  # skip first 3000 lines
            if len(row) >= 2:
                inst = row[1].strip()
                if inst:
                    instance_counter[inst] += 1

    setup_instance_counts[label] = instance_counter

# --------- Build DataFrame (counts) ---------
df_counts = pd.DataFrame(setup_instance_counts).fillna(0).astype(int)

# Natural order for instances and preserve column order from folders
all_instances = sorted(df_counts.index.tolist(), key=natural_key)
df_counts = df_counts.reindex(index=all_instances)
df_counts = df_counts.reindex(columns=list(folders.keys()))
df_counts.index = pd.CategoricalIndex(df_counts.index, categories=all_instances, ordered=True)

# --------- Compute weights (percentage per strategy) ---------
df_weights = df_counts.div(df_counts.sum(axis=0), axis=1) * 100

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

# Center y-tick labels on each row
import numpy as np
ax.set_yticks(np.arange(len(all_instances)) + 0.5)
ax.set_yticklabels(all_instances, rotation=0)

plt.xlabel("Strategy")
plt.ylabel("Instance")
plt.tight_layout()
plt.savefig('plots/request_weight_post.pdf', format='pdf', bbox_inches='tight')
plt.show()

print("✅ Saved to: plots/request_weight_post.pdf")
