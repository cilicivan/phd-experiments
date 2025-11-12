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
MAX_ROWS_PER_FILE = None   # e.g. 1000 to limit, or None for all rows
ANNOTATE_ERRORS   = True   # show numbers on the heatmap

# --------- Reader ---------
def read_log_file(filepath, max_rows=None):
    """
    Returns list of tuples: (instanceId, httpCode)
    Accepts header or headerless lines:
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
                if "timestamp" in hdr and "httpcode" in hdr:
                    first = False
                    continue
                first = False
            try:
                inst = row[1].strip()
                code = int(row[5])
            except Exception:
                continue
            if inst:
                out.append((inst, code))
    return out

# --------- Aggregate per setup ---------
folder_instance_errors = {}   # label -> {inst -> error_count}
folder_instance_total  = {}   # label -> {inst -> total_count}

for label, path in folders.items():
    inst_errors = {}
    inst_total = {}
    if not os.path.isdir(path):
        print(f"[WARN] missing folder: {path}")
        folder_instance_errors[label] = {}
        folder_instance_total[label] = {}
        continue

    for filename in os.listdir(path):
        if not (filename.endswith(".csv") or filename.endswith(".log")):
            continue
        fp = os.path.join(path, filename)
        for inst, code in read_log_file(fp, MAX_ROWS_PER_FILE):
            inst_total[inst] = inst_total.get(inst, 0) + 1
            if code != 200:
                inst_errors[inst] = inst_errors.get(inst, 0) + 1

    folder_instance_errors[label] = inst_errors
    folder_instance_total[label] = inst_total

# --------- Natural sort for instance IDs (i1, i2, ..., i10) ---------
def natural_key(text):
    # Split into text/number chunks; number chunks become ints for numeric sort
    return [int(s) if s.isdigit() else s for s in re.split(r'(\d+)', str(text))]

all_instances = sorted(
    set().union(*[set(d.keys()) for d in folder_instance_total.values()]),
    key=natural_key
)

# --------- Build DataFrames (as floats) ---------
df_errors = pd.DataFrame(index=all_instances, columns=list(folders.keys()), dtype=float)
df_totals = pd.DataFrame(index=all_instances, columns=list(folders.keys()), dtype=float)

for label in folders.keys():
    for inst in all_instances:
        total  = float(folder_instance_total[label].get(inst, 0))
        errors = float(folder_instance_errors[label].get(inst, 0))
        df_errors.loc[inst, label] = errors if total > 0 else np.nan
        df_totals.loc[inst, label] = total  if total > 0 else np.nan

# Lock the row order explicitly
df_errors = df_errors.reindex(index=all_instances)
df_totals = df_totals.reindex(index=all_instances)
for df in (df_errors, df_totals):
    df.index = pd.CategoricalIndex(df.index, categories=all_instances, ordered=True)

# --------- Compute Error Rate (%) ---------
df_error_rate = (df_errors / df_totals) * 100.0
df_error_rate = df_error_rate.astype(float)

# --------- Robust color scaling ---------
vals = df_error_rate.to_numpy(dtype=float)
finite_mask = np.isfinite(vals)
if finite_mask.any():
    vmin = 0.0
    vmax = np.nanpercentile(vals, 95)
    if not np.isfinite(vmax) or vmax <= vmin:
        vmax = np.nanmax(vals)
else:
    vmin = vmax = None

# --------- Plot: Error Rate Heatmap ---------
os.makedirs("plots", exist_ok=True)
plt.figure(figsize=(8, max(6, 0.3*len(all_instances))))

ax = sns.heatmap(
    df_error_rate,            # keep natural order
    cmap="Oranges",
    annot=ANNOTATE_ERRORS,
    fmt=".1f",
    linewidths=0.2,
    linecolor="white",
    cbar_kws={"label": "Failure Rate (%)"},
    vmin=vmin, vmax=vmax
)

# Center y-tick labels on the rows
ax.set_yticks(np.arange(len(all_instances)) + 0.5)
ax.set_yticklabels(all_instances, rotation=0)

plt.xlabel("Strategy")
plt.ylabel("Instance")
plt.tight_layout()
plt.savefig('plots/error_rate_heatmap.pdf', format='pdf', bbox_inches='tight')
plt.show()
print("✅ Saved to: plots/error_rate_heatmap.pdf")
