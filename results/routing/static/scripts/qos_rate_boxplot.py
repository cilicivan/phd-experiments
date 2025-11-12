import os
import re
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------- Config ----------------
SCENARIOS = [f"europe_10_v{i}" for i in range(1, 6)]
CONFIGS = {
    "proxy-mity 1.0":      "proximity_1.0",
    "proxy-mity 0.9":      "proximity_0.9",
    "Dec-SARSA":        "dec-sarsa",
    "QEdgeProxy":   "qedgeproxy",
}
BASE = "../"           # top-level folder
TAU_MS = 80             # latency threshold
RHO = 0.90              # required QoS success rate per client
USE_TAIL = None         # e.g., 500 for last 500 samples; None = all rows
CSV_PATTERN = re.compile(r'n(\d+)_c(\d+)\.csv')

# ------------- Helper to compute % clients meeting QoS per (scenario, config) -------------
def pct_clients_meeting_qos(folder_path, tau_ms=80, rho=0.90, use_tail=None):
    """
    Returns: percentage in [0,100], total_clients, qualifying_clients
    """
    if not os.path.isdir(folder_path):
        return None, 0, 0

    qualifying = 0
    total_clients = 0

    for fname in os.listdir(folder_path):
        m = CSV_PATTERN.match(fname)
        if not m:
            continue
        fp = os.path.join(folder_path, fname)
        try:
            df = pd.read_csv(fp, on_bad_lines='warn')
        except Exception:
            continue
        if 'Latency (ms)' not in df.columns:
            continue

        lat = df.tail(100)['Latency (ms)']
        if use_tail is not None:
            lat = lat.tail(use_tail)

        if len(lat) == 0:
            continue

        succ_rate = ((lat < tau_ms) & (lat > 0)).mean()
        total_clients += 1
        if succ_rate >= rho:
            qualifying += 1

    if total_clients == 0:
        return None, 0, 0

    pct = 100.0 * qualifying / total_clients
    return pct, total_clients, qualifying

# ------------- Aggregate all (scenario, config) results -------------
rows = []
for i, scen in enumerate(SCENARIOS):
    for cfg_label, cfg_folder in CONFIGS.items():
        path = os.path.join(BASE, scen, "30-4", cfg_folder)
        pct, tot, qual = pct_clients_meeting_qos(path, TAU_MS, RHO, USE_TAIL)
        if pct is not None:
            rows.append({
                "Scenario": "scenario " + str(i+1),
                "Config": cfg_label,
                "PctClients": pct,
                "TotalClients": tot,
                "QualifyingClients": qual
            })

df = pd.DataFrame(rows)
if df.empty:
    raise RuntimeError("No data found. Check paths and file names.")

# ------------- Print a compact summary -------------
summary = (
    df.groupby("Config")["PctClients"]
      .agg(["mean", "std", "min", "max"])
      .sort_values("mean", ascending=False)
      .round(2)
)
print("\n% of clients meeting QoS (≥ 90%) across 5 scenarios:")
print(summary.to_string())

# ------------- Plot: boxplot + scenario points -------------
plt.figure(figsize=(8, 5))
sns.boxplot(x="Config", y="PctClients", data=df, showfliers=False, palette="Set2")
#sns.stripplot(x="Config", y="PctClients", data=df, hue="Scenario",
#              dodge=False, jitter=0.12, alpha=0.75, color="black")

#sns.stripplot(x="Config", y="PctClients", data=df,
#              dodge=False, jitter=0.12, alpha=0.75, color="black")
plt.legend([],[], frameon=False)  # suppress legend

plt.ylabel("% of Clients ≥ QoS target")
plt.xlabel("Strategy")
#plt.title("Clients Meeting QoS (≥90%) Across 5 Scenarios")
plt.ylim(0, 100)
plt.grid(True, ls="--", alpha=0.4)

# put legend bottom-right (for the target line + scenarios)
plt.legend(loc="lower right", fontsize=8)
plt.tight_layout()
plt.savefig("plots/qos_rate_boxplot.pdf", bbox_inches="tight")
plt.show()
