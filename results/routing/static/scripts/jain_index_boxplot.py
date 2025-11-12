import os
import csv
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter

# ---------------- Config ----------------
SCENARIOS = [f"europe_10_v{i}" for i in range(1, 6)]
CONFIGS = {
    "proxy-mity 1.0":      "proximity_1.0/proxies",
    "proxy-mity 0.9":      "proximity_0.9/proxies",
    "Dec-SARSA":        "dec-sarsa/proxies",
    "QEdgeProxy":   "qedgeproxy/proxies",
}
BASE = "../"                 # top-level folder
MAX_ROWS_PER_FILE = 1000       # per-file cap (set None for all rows)
CSV_OR_LOG = (".csv", ".log")  # acceptable file suffixes

# ---------------- Jain's Index ----------------
def jains_index(counts):
    counts = np.asarray(counts, dtype=float)
    s1, s2 = counts.sum(), (counts**2).sum()
    if s1 <= 0 or s2 <= 0:
        return np.nan
    return (s1**2) / (len(counts) * s2)

# Count per instance from all proxy logs in a folder (first MAX_ROWS_PER_FILE rows per file)
def counts_per_instance(folder_path, max_rows=None):
    ctr = Counter()
    if not os.path.isdir(folder_path):
        return ctr
    for fname in os.listdir(folder_path):
        if not fname.endswith(CSV_OR_LOG):
            continue
        fp = os.path.join(folder_path, fname)
        try:
            with open(fp, "r", newline="") as f:
                reader = csv.reader(f)
                for i, row in enumerate(reader):
                    if max_rows is not None and i >= max_rows:
                        break
                    if len(row) >= 2:
                        inst = str(row[1]).strip()
                        if inst:
                            ctr[inst] += 1
        except Exception:
            # Skip unreadable/malformed files silently
            continue
    return ctr

# ---------------- Aggregate per (scenario, config) ----------------
rows = []
for i, scen in enumerate(SCENARIOS):
    for cfg_label, cfg_subpath in CONFIGS.items():
        folder = os.path.join(BASE, scen, "30-4", cfg_subpath)
        ctr = counts_per_instance(folder, MAX_ROWS_PER_FILE)
        # Build consistent vector over all seen instances in this (scenario,config)
        if len(ctr) == 0:
            j = np.nan
            total = 0
        else:
            counts = np.array(list(ctr.values()), dtype=float)
            j = jains_index(counts)
            total = int(counts.sum())
        rows.append({
            "Scenario": "scenario " + str(i+1),
            "Config": cfg_label,
            "Jain": j,
            "TotalRequestsCounted": total,
            "Folder": folder
        })

df = pd.DataFrame(rows)
if df.empty or df["Jain"].isna().all():
    raise RuntimeError("No Jain values computed. Check paths and file formats.")

# ---------------- Summary print ----------------
summary = (
    df.groupby("Config")["Jain"]
      .agg(["mean", "std", "min", "max", "count"])
      .round(3)
      .sort_values("mean", ascending=False)
)
print("\nJain's Fairness Index across scenarios (1 = perfectly balanced):")
print(summary.to_string())

# ---------------- Plot: boxplot + scenario points ----------------
plt.figure(figsize=(8, 5))
sns.boxplot(x="Config", y="Jain", data=df, showfliers=False, palette="Set2")
#sns.stripplot(x="Config", y="Jain", data=df, hue="Scenario",
#              dodge=False, jitter=0.12, alpha=0.8, color="black")
#sns.stripplot(x="Config", y="Jain", data=df,
#              dodge=False, jitter=0.12, alpha=0.75, color="black")
plt.legend([],[], frameon=False)  # suppress legend

plt.ylim(0, 1.02)
plt.ylabel("Jain's Fairness Index")
plt.xlabel("Strategy")
#plt.title("Load-Balancing Fairness (Jain) Across 5 Scenarios")

# Legend bottom-right
plt.legend(loc="lower right", fontsize=8)
plt.grid(True, ls="--", alpha=0.4)
plt.tight_layout()
plt.savefig("plots/jain_index_boxplot.pdf", bbox_inches="tight")
plt.show()
