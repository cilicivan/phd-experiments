# analyze_load.py
import argparse
import numpy as np
import pandas as pd

def load_dataset(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    # types & cleanup
    df['phase'] = df['phase'].astype(str)
    df['ok'] = df['ok'].astype(str).str.lower().isin(['true', '1', 'yes'])
    for col in ['rate_rps','req_id','http_status']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    for col in ['sched_unix_ms','start_unix_ms','end_unix_ms','latency_ms']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=['rate_rps','sched_unix_ms','latency_ms'])
    return df

def achieved_rps(group: pd.DataFrame, use_sched=True) -> float:
    """Compute achieved RPS in the *measure* window for a given rate group."""
    g = group[group['phase'] == 'measure']
    if g.empty:
        return np.nan
    t0 = g['sched_unix_ms' if use_sched else 'start_unix_ms'].min()
    t1 = g['sched_unix_ms' if use_sched else 'start_unix_ms'].max()
    duration_s = max((t1 - t0)/1000.0, 1e-9)
    return len(g) / duration_s

def scv(x: np.ndarray) -> float:
    """Squared Coefficient of Variation = Var/Mean^2; returns np.nan if not enough data."""
    if x.size < 2:
        return np.nan
    m = x.mean()
    v = x.var(ddof=1)
    return float(v / (m*m)) if m > 0 else np.nan

def per_rate_stats(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for rate, grp in df.groupby('rate_rps'):
        m = grp[grp['phase']=='measure']
        if m.empty:
            continue
        # latency stats on successes
        succ = m[m['ok']]
        err_rate = 1.0 - (len(succ) / len(m)) if len(m) else np.nan
        lat = succ['latency_ms'].to_numpy()
        mean_ms = float(np.mean(lat)) if len(lat) else np.nan
        p50_ms  = float(np.percentile(lat, 50)) if len(lat) else np.nan
        p90_ms  = float(np.percentile(lat, 90)) if len(lat) else np.nan
        p99_ms  = float(np.percentile(lat, 99)) if len(lat) else np.nan

        # achieved RPS (using scheduled times to represent offered load)
        ach = achieved_rps(grp, use_sched=True)

        # arrival SCV from scheduled inter-arrivals
        sm = m.sort_values('sched_unix_ms')
        inter = np.diff(sm['sched_unix_ms'].to_numpy())/1000.0
        ca2 = scv(inter)

        rows.append(dict(
            rate_cfg=float(rate),
            achieved_rps=ach,
            n_total=int(len(m)),
            n_ok=int(len(succ)),
            error_rate=err_rate,
            mean_ms=mean_ms,
            p50_ms=p50_ms,
            p90_ms=p90_ms,
            p99_ms=p99_ms,
            ca2=ca2
        ))
    stats = pd.DataFrame(rows).sort_values('rate_cfg')
    return stats

def estimate_idle_and_mu(stats: pd.DataFrame):
    """Idle latency from lowest-rate p50; mu from that (single worker)."""
    low = stats.iloc[0]
    L_idle_ms = float(low['p50_ms'])
    mu_single = 1000.0 / L_idle_ms  # req/s
    return L_idle_ms, mu_single

def fit_alpha(stats: pd.DataFrame, L_idle_ms: float, mu_eff: float):
    """Least-squares fit of alpha in OF = 1 + alpha * rho/(1-rho)."""
    # Use achieved RPS to compute rho
    rho = stats['achieved_rps'].to_numpy() / mu_eff
    R   = stats['mean_ms'].to_numpy()
    # build x,y only for sane rho
    mask = (rho > 0) & (rho < 0.90) & np.isfinite(R)
    if mask.sum() < 2:
        return np.nan
    x = rho[mask] / (1.0 - rho[mask])
    y = (R[mask] / L_idle_ms) - 1.0
    # LS through origin
    alpha = float(np.dot(x, y) / np.dot(x, x))
    return alpha

def estimate_cs2_from_lowrate(df: pd.DataFrame, lowest_rate: float) -> float:
    """At low load, response≈service; use SCV of latency at lowest rate successes."""
    m = df[(df['phase']=='measure') & (df['rate_rps']==lowest_rate) & (df['ok'])]
    lat = m['latency_ms'].to_numpy()
    return scv(lat) if lat.size > 5 else np.nan

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csv', help='dataset_poisson_v2.csv')
    ap.add_argument('--workers', type=int, default=1, help='parallel workers (c)')
    ap.add_argument('--out_stats', default='per_rate_stats.csv')
    ap.add_argument('--out_model', default='model_summary.csv')
    args = ap.parse_args()

    df = load_dataset(args.csv)
    # compute stats
    stats = per_rate_stats(df)
    if stats.empty:
        raise SystemExit("No measured data found. Check 'phase' column contents.")

    # idle + mu
    L_idle_ms, mu_single = estimate_idle_and_mu(stats)
    mu_eff = mu_single * max(1, args.workers)

    # fit alpha (regression)
    alpha_hat = fit_alpha(stats, L_idle_ms, mu_eff)

    # optional: theoretical alpha from SCVs
    lowest_rate = float(stats.iloc[0]['rate_cfg'])
    cs2 = estimate_cs2_from_lowrate(df, lowest_rate)
    # Use median ca2 across rates as a robust estimate of arrival variability
    ca2 = float(stats['ca2'].median()) if 'ca2' in stats and stats['ca2'].notna().any() else np.nan
    alpha_scv = (ca2 + cs2)/2.0 if (np.isfinite(ca2) and np.isfinite(cs2)) else np.nan

    # add rho, predictions, residuals to stats
    stats = stats.copy()
    stats['rho'] = stats['achieved_rps'] / mu_eff
    stats['pred_mean_ms_alpha_hat'] = L_idle_ms * (1.0 + alpha_hat * stats['rho']/(1.0 - stats['rho']))
    stats['residual_ms'] = stats['mean_ms'] - stats['pred_mean_ms_alpha_hat']

    # write outputs
    stats.to_csv(args.out_stats, index=False)

    model = pd.DataFrame([{
        'L_idle_ms': L_idle_ms,
        'mu_single_rps': mu_single,
        'workers_c': int(args.workers),
        'mu_eff_rps': mu_eff,
        'alpha_hat_regression': alpha_hat,
        'alpha_from_SCVs': alpha_scv,
        'ca2_median': ca2,
        'cs2_lowrate': cs2,
        'formula': 'E[R]=L_idle*(1+alpha*rho/(1-rho)), rho=lambda/mu_eff'
    }])
    model.to_csv(args.out_model, index=False)

    # quick console summary
    print("\n=== Model ===")
    print(f"L_idle_ms           : {L_idle_ms:.3f}")
    print(f"mu_single_rps       : {mu_single:.6f}")
    print(f"workers (c)         : {args.workers}")
    print(f"mu_eff_rps          : {mu_eff:.6f}")
    print(f"alpha_hat (regress) : {alpha_hat:.6f}")
    if np.isfinite(alpha_scv):
        print(f"alpha_from_SCVs     : {alpha_scv:.6f}  (ca2={ca2:.3f}, cs2={cs2:.3f})")
    print("\n=== Per-rate (achieved) ===")
    show = stats[['rate_cfg','achieved_rps','rho','error_rate','mean_ms','p50_ms','p90_ms','pred_mean_ms_alpha_hat','residual_ms']]
    print(show.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

if __name__ == '__main__':
    main()
