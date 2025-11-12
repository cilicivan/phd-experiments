import os
import re
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# ---------------- Config ----------------
SCENARIO = "europe_10_v1"   # just v1
CONFIGS = {
    "proxy-mity 1.0": "proximity_1.0",
    "proxy-mity 0.9": "proximity_0.9",
    "Dec-SARSA":        "dec-sarsa",
    "QEdgeProxy":     "qedgeproxy",
}
BASE = "../"
TAU_MS = 80
RHO = 0.90
CSV_PATTERN = re.compile(r'n(\d+)_c(\d+)\.csv')

REQ_RATE = 10               # requests per second
WINDOW_SEC = 10
WINDOW_REQ = int(WINDOW_SEC * REQ_RATE)  # 100 requests

# ---------------- Rolling QoS % across clients ----------------
def pct_clients_ok_over_time(folder_path, tau_ms=80, rho=0.90, req_rate=10, window_req=100):
    """
    Returns a DataFrame with:
      - 'Second' (integer seconds)
      - 'PctClientsOK' (percentage of clients meeting QoS in last 10s)
    """
    if not os.path.isdir(folder_path):
        return None

    client_ok_series = []
    max_len = 0

    for fname in os.listdir(folder_path):
        if not CSV_PATTERN.match(fname):
            continue
        fp = os.path.join(folder_path, fname)
        try:
            df = pd.read_csv(fp, on_bad_lines='warn')
        except Exception:
            continue
        if 'Latency (ms)' not in df.columns or df.empty:
            continue

        lat = df['Latency (ms)'].reset_index(drop=True)
        success = ((lat < tau_ms) & (lat > 0)).astype(float)

        # Rolling success ratio over last N requests
        roll_frac = success.rolling(window=window_req, min_periods=window_req).mean()
        roll_ok = (roll_frac >= rho)

        client_ok_series.append(roll_ok.reset_index(drop=True))
        max_len = max(max_len, len(roll_ok))

    if not client_ok_series:
        return None

    # Align clients and compute % OK at each request
    aligned = pd.concat(client_ok_series, axis=1)
    pct_clients_ok_per_request = aligned.mean(axis=1, skipna=True) * 100.0

    # Sample once per second (end of each second)
    n_requests = len(pct_clients_ok_per_request)
    max_second = (n_requests - 1) // req_rate
    sec_indices = np.arange(1, max_second + 1) * req_rate - 1
    sec_values = pct_clients_ok_per_request.iloc[sec_indices].reset_index(drop=True)

    return pd.DataFrame({
        "Second": np.arange(1, max_second + 1),
        "PctClientsOK": sec_values
    })

# ---------------- Plot Rolling QoS (v1 only) ----------------
plt.figure(figsize=(10, 6))
for cfg_label, cfg_folder in CONFIGS.items():
    path = os.path.join(BASE, cfg_folder)
    df_pct = pct_clients_ok_over_time(path, TAU_MS, RHO, REQ_RATE, WINDOW_REQ)
    if df_pct is None or df_pct.empty:
        print(f"[warn] No data for {cfg_label}")
        continue
    sns.lineplot(x="Second", y="PctClientsOK", data=df_pct, label=cfg_label, linewidth=1.8)

INSTANCE_REMOVED_SEC = 75
plt.axvline(
    x=INSTANCE_REMOVED_SEC,
    color="red",
    linestyle="--",
    linewidth=1.5,
    alpha=0.8,
    label="Instance removed"
)


plt.xlabel("Time (seconds)")
plt.ylabel("% of Clients Meeting QoS (rolling last 10 s)")
#plt.title(f"Rolling QoS Success Rate Over Time — {SCENARIO}")
plt.ylim(0, 100)
plt.grid(True, ls="--", alpha=0.4)
plt.legend(title="Strategy")
plt.tight_layout()
os.makedirs("plots", exist_ok=True)
plt.savefig(f"plots/instance_remove_rolling_qos.pdf", bbox_inches="tight")
plt.show()
