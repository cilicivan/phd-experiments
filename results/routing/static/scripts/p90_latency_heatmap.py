import os
import re
import csv
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# --------- Inputs: label -> folder path ---------
parent_directory = '../europe_10_v1/30-4/' 
folders = {
    "proxy-mity 1.0": parent_directory + "proximity_1.0/proxies",
    "proxy-mity 0.9": parent_directory + "proximity_0.9/proxies",
    "Dec-SARSA":        parent_directory + "dec-sarsa/proxies",
    "QEdgeProxy":     parent_directory + "qedgeproxy/proxies",
}

# --------- Config ---------
MAX_ROWS_PER_FILE = None     # e.g. 1000 to limit, or None for all rows
FILTER_HTTP_200   = True     # only include httpCode == 200
ANNOTATE_LATENCY  = True     # show numbers on the latency heatmap
PERCENTILE        = 90       # p90; change to 95 for p95, etc.

# --------- Reader ---------
def read_log_file(filepath, max_rows=None):
    """
    Returns list of tuples: (instanceId, processingLatency, httpCode)
    Accepts either header row or headerless lines:
    timestamp,instanceId,nodeName,overallLatency,processingLatency,httpCode
    """
    out = []
    with open(filepath, "r", newline="") as f:
        reader = csv.reader(f)
        first = True
        for i, row in enumerate(reader):
            if max_rows is not None and i >= max_rows:
                break
            if not row or len(row) < 6:
                continue
            if first:
                hdr = [c.strip().lower() for c in row]
                if "timestamp" in hdr and "processinglatency" in hdr:
                    first = False
                    continue
                first = False
            try:
                inst = row[1].strip()
                p_lat = float(row[4])
                code  = int(row[5])
            except Exception:
                continue
            out.append((inst, p_lat, code))
    return out

# --------- Aggregate per setup ---------
folder_instance_vals = {}
folder_instance_cnts = {}

for label, path in folders.items():
    inst_vals = {}
    inst_cnts = {}
    if not os.path.isdir(path):
        print(f"[WARN] missing folder: {path}")
        folder_instance_vals[label] = {}
        folder_instance_cnts[label] = {}
        continue

    for filename in os.listdir(path):
        if not (filename.endswith(".csv") or filename.endswith(".log")):
            continue
        fp = os.path.join(path, filename)
        for inst, p_lat, code in read_log_file(fp, MAX_ROWS_PER_FILE):
            if FILTER_HTTP_200 and code != 200:
                continue
            if not inst:
                continue
            inst_vals.setdefault(inst, []).append(p_lat)
            inst_cnts[inst] = inst_cnts.get(inst, 0) + 1

    folder_instance_vals[label] = inst_vals
    folder_instance_cnts[label] = inst_cnts

# --------- Natural sort for instance IDs (i1, i2, ..., i10) ---------
def natural_key(text):
    # Split into text/number chunks; number chunks become ints for numeric sort
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(text))]

all_instances = sorted(
    set().union(*[set(d.keys()) for d in folder_instance_vals.values()]),
    key=natural_key
)

# --------- Build DataFrames ---------
df_pXX = pd.DataFrame(index=all_instances, columns=list(folders.keys()), dtype=float)
df_cnt = pd.DataFrame(index=all_instances, columns=list(folders.keys()), dtype="Int64")

for label in folders.keys():
    for inst in all_instances:
        vals = folder_instance_vals[label].get(inst, [])
        cnt  = folder_instance_cnts[label].get(inst, 0)
        if vals:
            df_pXX.loc[inst, label] = np.percentile(np.array(vals, dtype=float), PERCENTILE)
        df_cnt.loc[inst, label] = int(cnt) if cnt else pd.NA

# Lock the row order explicitly
df_pXX = df_pXX.reindex(index=all_instances)
df_pXX.index = pd.CategoricalIndex(df_pXX.index, categories=all_instances, ordered=True)

# --------- Plot: pXX Processing Latency Heatmap ---------
plt.figure(figsize=(8, max(6, 0.3*len(all_instances))))

vals = np.asarray(df_pXX.values, dtype=float)
finite = np.isfinite(vals)
if finite.any():
    vmin = np.nanpercentile(vals, 5)
    vmax = np.nanpercentile(vals, 95)
else:
    vmin = vmax = None

ax = sns.heatmap(
    df_pXX,  # keep natural order
    cmap="Blues",
    annot=ANNOTATE_LATENCY,
    fmt=".1f",
    linewidths=0.2,
    linecolor="white",
    cbar_kws={"label": f"p{PERCENTILE} Processing Latency (ms)"},
    vmin=vmin, vmax=vmax
)

# ✅ Center y-tick labels (fix your issue)
ax.set_yticks(np.arange(len(all_instances)) + 0.5)
ax.set_yticklabels(all_instances, rotation=0)

plt.xlabel("Strategy")
plt.ylabel("Instance")
plt.tight_layout()

os.makedirs('plots', exist_ok=True)
outfile = f'plots/p{PERCENTILE}_processing_latency_heatmap.pdf'
plt.savefig(outfile, format='pdf', bbox_inches='tight')
plt.show()
print(f"✅ Saved to: {outfile}")
