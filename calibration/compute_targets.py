#!/usr/bin/env python3
"""Compute aggregate calibration targets from local tick files.

The synthetic market generator is held to the numbers this script writes. Only
aggregate statistics leave the machine: raw ticks are read, summarised and dropped.

Usage:
    python calibration/compute_targets.py --instrument XAUUSD \
        --input /path/to/XAUUSD_ticks.parquet [--input more.parquet ...] \
        [--label XAUUSD_2026Q2] [--out calibration/targets.json]

Input files need columns `time_msc` (epoch milliseconds, UTC), `bid` and `ask`,
as CSV or Parquet. Each run adds or replaces one dataset entry (keyed by --label)
in the output JSON, so several instruments and periods can share one file.
"""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import kurtosis

SCHEMA_VERSION = 1
GAP_SPLIT_MS = 120_000             # >2 min without a tick: the market is not trading
WEEKEND_GAP_MS = 24 * 3600 * 1000  # >24 h without a tick: weekend close
ROLLOVER_NY_MINUTE = 17 * 60       # 17:00 America/New_York
ROLLOVER_EXCLUDE = (-15, 90)       # minutes around rollover excluded from spike detection
SPIKE_RATIOS = (3.0, 5.0)
HAWKES_WINDOWS = 40
HAWKES_MIN_TICKS = 1000
SEED = 20261204

# UTC hour ranges, end-exclusive. Asia wraps midnight.
SESSIONS = {
    "asia": (23, 7),
    "london": (7, 12),
    "london_ny_overlap": (12, 16),
    "new_york": (16, 21),
    "late_ny": (21, 23),
}

DEFINITIONS = {
    "units": "Prices in quote currency. 'inc' = minimum price increment inferred from the data. "
             "Returns are natural-log returns of the mid price, also shown in basis points (bps).",
    "segment": f"A new segment starts after a gap of more than {GAP_SPLIT_MS // 1000} s without a tick. "
               "Differences and returns never cross a segment boundary.",
    "spread_by_hour": "Tick-weighted 5th/50th/95th percentile of ask-bid, grouped by UTC hour of the tick.",
    "spread_by_session": "Same, grouped by session (UTC hours, end-exclusive): "
                         + ", ".join(f"{k} {a:02d}-{b:02d}" for k, (a, b) in SESSIONS.items()) + ".",
    "rollover": "Offset = minutes from 17:00 America/New_York (DST-aware). Profile = median spread per offset "
                "minute divided by the median spread at offsets -120..-61. start = first offset >= -60 where "
                "the ratio reaches 1.5; normalised = first offset after the peak where the median spread stays "
                "within max(1.2 x baseline, baseline + 1 inc) for 5 consecutive minutes with ticks (null = not within +120 min). closed_minutes = offsets with ticks on fewer than 10% of days.",
    "spread_spikes": "Baseline = median spread of the tick's own calendar hour (so the baseline follows the "
                     "price level across the period, while spikes lasting seconds barely move it). A spike episode is a run of consecutive "
                     "ticks (same segment) with spread > ratio x baseline, outside rollover offsets "
                     f"{ROLLOVER_EXCLUDE[0]}..{ROLLOVER_EXCLUDE[1]}. Duration runs from the first spiking tick "
                     "to the first tick back under the threshold. No news calendar: these are statistical events.",
    "arrivals": "Inter-arrival = time between consecutive ticks in the same segment. Ticks per minute = count "
                "per calendar minute with at least one tick, median per UTC hour. Burstiness B = "
                "(sd - mean)/(sd + mean) of inter-arrivals (0 = Poisson, toward 1 = bursty).",
    "hawkes": f"Univariate Hawkes process, exponential kernel, fitted by maximum likelihood on {HAWKES_WINDOWS} "
              "randomly chosen (seeded) full UTC hours with no internal gap. Intensity "
              "lambda(t) = mu + alpha * sum exp(-beta (t - t_i)). branching_ratio = alpha/beta (share of ticks "
              "triggered by earlier ticks). Statistical fit, not machine learning.",
    "volatility_clustering": "1-minute returns from the last mid of consecutive minutes in the same segment. "
                             "Autocorrelation of |r| at lags 1, 5, 30, 60 minutes.",
    "tails": "Excess kurtosis (Fisher) and 0.1%/99.9% quantiles of 1-minute and 5-minute returns.",
    "microstructure": "dmid = tick-to-tick change of the mid within a segment. bounce = lag-1 autocorrelation "
                      "of dmid (all ticks, and non-zero changes only). Step distribution = share of tick-to-tick "
                      "|bid change| in increments.",
    "daily_breaks": "Gaps between 2 minutes and 24 hours: count per trading day, duration, and start time in "
                    "New York local time.",
    "weekend_gaps": "Gaps over 24 hours (weekends, plus holiday closures such as Christmas and New Year). gap = first mid after reopening minus last mid before closing, in units "
                    "of the dataset's median spread and in bps. reopen_spread_ratio = median spread in the first "
                    "10 minutes after reopening / dataset median spread.",
}


# ---------------------------------------------------------------- loading

def load(paths: list[Path]) -> pd.DataFrame:
    frames = []
    for p in paths:
        cols = ["time_msc", "bid", "ask"]
        df = pd.read_parquet(p, columns=cols) if p.suffix == ".parquet" else pd.read_csv(p, usecols=cols)
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values("time_msc", kind="stable").reset_index(drop=True)
    return df


def infer_increment(bid: np.ndarray) -> float:
    sample = bid[:: max(1, len(bid) // 200_000)]
    for d in range(0, 8):
        scaled = sample * 10**d
        if np.all(np.abs(scaled - np.round(scaled)) < 1e-6):
            return 10.0**-d
    return 1e-8


def pct(a: np.ndarray, qs) -> list[float]:
    if a.size == 0:
        return [None] * len(qs)
    return [float(x) for x in np.percentile(a, qs)]


def r6(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return float(f"{x:.6g}")


def rnd(obj):
    if isinstance(obj, dict):
        return {k: rnd(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [rnd(v) for v in obj]
    if isinstance(obj, (float, np.floating)):
        return r6(float(obj))
    if isinstance(obj, np.integer):
        return int(obj)
    return obj


# ---------------------------------------------------------------- statistics

def spread_stats(spread, hour, inc):
    by_hour = {}
    medians = np.full(24, np.nan)
    for h in range(24):
        s = spread[hour == h]
        if s.size:
            p5, p50, p95 = pct(s, [5, 50, 95])
            medians[h] = p50
            by_hour[f"{h:02d}"] = {"p5": p5, "p50": p50, "p95": p95, "n_ticks": int(s.size)}
    by_session = {}
    for name, (a, b) in SESSIONS.items():
        mask = (hour >= a) & (hour < b) if a < b else (hour >= a) | (hour < b)
        s = spread[mask]
        if s.size:
            p5, p50, p95 = pct(s, [5, 50, 95])
            by_session[name] = {"p5": p5, "p50": p50, "p95": p95, "n_ticks": int(s.size)}
    p5, p50, p95 = pct(spread, [5, 50, 95])
    overall = {"p5": p5, "p50": p50, "p95": p95, "p50_in_inc": p50 / inc}
    return overall, by_hour, by_session, medians


def rollover_stats(spread, offset, day_id, inc):
    mask = np.abs(offset) <= 120
    df = pd.DataFrame({"off": offset[mask], "s": spread[mask], "day": day_id[mask]})
    prof = df.groupby("off")["s"].median()
    days_per_off = df.groupby("off")["day"].nunique()
    n_days = max(1, len(np.unique(day_id)))
    base = df.loc[(df.off >= -120) & (df.off <= -61), "s"].median()
    full = pd.Series(np.nan, index=np.arange(-120, 121))
    full.loc[prof.index] = prof.values / base
    coverage = pd.Series(0.0, index=np.arange(-120, 121))
    coverage.loc[days_per_off.index] = days_per_off.values / n_days
    closed = [int(o) for o in coverage.index if coverage[o] < 0.10]

    win = full.loc[-60:120].dropna()
    peak_off = int(win.idxmax()) if len(win) else None
    peak_ratio = float(win.max()) if len(win) else None
    start = next((int(o) for o, v in win.items() if v >= 1.5), None)
    normalised = None
    if peak_off is not None:
        after = full.loc[peak_off:120].dropna()
        limit = max(1.2, (base + inc * 1.001) / base)
        run = 0
        for o, v in after.items():
            run = run + 1 if v <= limit else 0
            if run == 5:
                normalised = int(o) - 4
                break
    every5 = {str(int(o)): (None if np.isnan(full[o]) else float(full[o])) for o in range(-60, 121, 5)}
    return {
        "baseline_spread": float(base),
        "peak_ratio": peak_ratio,
        "peak_offset_min": peak_off,
        "start_offset_min": start,
        "normalised_offset_min": normalised,
        "closed_offsets_min": compress_ranges(closed),
        "ratio_profile_every_5min": every5,
    }


def compress_ranges(xs):
    if not xs:
        return []
    out, a, b = [], xs[0], xs[0]
    for x in xs[1:]:
        if x == b + 1:
            b = x
        else:
            out.append([a, b])
            a = b = x
    out.append([a, b])
    return out


def spike_stats(t, spread, seg, offset, n_days):
    hour_bucket = t // 3_600_000
    base = pd.Series(spread).groupby(hour_bucket).transform("median").to_numpy()
    eligible = ~((offset >= ROLLOVER_EXCLUDE[0]) & (offset <= ROLLOVER_EXCLUDE[1]))
    out = {}
    for ratio in SPIKE_RATIOS:
        r = spread / base
        flag = (r > ratio) & eligible
        f = flag.astype(np.int8)
        d = np.diff(np.concatenate([[0], f, [0]]))
        starts = np.flatnonzero(d == 1)
        ends = np.flatnonzero(d == -1)  # index of first non-flag tick after run
        durations, peaks = [], []
        for s, e in zip(starts, ends):
            if e < len(t) and seg[e] == seg[s]:
                durations.append((t[e] - t[s]) / 1000.0)
            else:
                durations.append((t[e - 1] - t[s]) / 1000.0)
            peaks.append(r[s:e].max())
        durations = np.asarray(durations)
        peaks = np.asarray(peaks)
        out[f"gt_{ratio:g}x"] = {
            "episodes": int(len(starts)),
            "episodes_per_trading_day": len(starts) / n_days,
            "duration_s": dict(zip(["p50", "p90", "p99"], pct(durations, [50, 90, 99]))),
            "peak_ratio": dict(zip(["p50", "p90"], pct(peaks, [50, 90]))),
        }
    return out


def hawkes_A(t, beta):
    """A_i = sum_{j<i} exp(-beta (t_i - t_j)), computed in overflow-safe blocks."""
    n = len(t)
    A = np.empty(n)
    span = 300.0 / beta
    i = 0
    carry_t, carry_s = None, 0.0
    while i < n:
        j = max(int(np.searchsorted(t, t[i] + span, "right")), i + 1)
        tb = t[i:j] - t[i]
        e = np.exp(beta * tb)
        cs_excl = np.concatenate([[0.0], np.cumsum(e)[:-1]])
        within = np.exp(-beta * tb) * cs_excl
        prev = carry_s * np.exp(-beta * (t[i:j] - carry_t)) if carry_t is not None else 0.0
        A[i:j] = within + prev
        carry_s, carry_t = A[j - 1] + 1.0, t[j - 1]
        i = j
    return A


def hawkes_fit(t, T):
    n_ev = len(t)

    def nll(p):
        mu, n, beta = math.exp(p[0]), 1 / (1 + math.exp(-p[1])), math.exp(p[2])
        alpha = n * beta
        A = hawkes_A(t, beta)
        lam = mu + alpha * A
        comp = mu * T + n * np.sum(1.0 - np.exp(-beta * (T - t)))
        return -(np.sum(np.log(lam)) - comp)

    x0 = [math.log(0.5 * n_ev / T), 0.0, 0.0]
    res = minimize(nll, x0, method="Nelder-Mead", options={"maxiter": 600, "xatol": 1e-4, "fatol": 1e-3})
    mu, n, beta = math.exp(res.x[0]), 1 / (1 + math.exp(-res.x[1])), math.exp(res.x[2])
    return mu, n, beta


def arrival_stats(t, seg, hour):
    dt = np.diff(t)
    same = seg[1:] == seg[:-1]
    ia = dt[same] / 1000.0
    mean, sd = float(ia.mean()), float(ia.std())
    minute = t // 60_000
    m_unique, counts = np.unique(minute, return_counts=True)
    m_hour = (m_unique // 60) % 24
    per_min_by_hour = {f"{h:02d}": float(np.median(counts[m_hour == h])) for h in range(24) if np.any(m_hour == h)}

    # Hawkes on full UTC hours with no internal gap
    hour_id = t // 3_600_000
    h_unique, h_start = np.unique(hour_id, return_index=True)
    h_end = np.append(h_start[1:], len(t))
    candidates = []
    for hid, a, b in zip(h_unique, h_start, h_end):
        if b - a >= HAWKES_MIN_TICKS and seg[a] == seg[b - 1]:
            candidates.append((a, b, hid))
    rng = np.random.default_rng(SEED)
    pick = rng.choice(len(candidates), size=min(HAWKES_WINDOWS, len(candidates)), replace=False)
    fits = []
    for k in sorted(pick):
        a, b, hid = candidates[k]
        tw = (t[a:b] - hid * 3_600_000) / 1000.0
        fits.append(hawkes_fit(tw, 3600.0))
    fits = np.asarray(fits)
    hawkes = {
        "windows_fitted": int(len(fits)),
        "branching_ratio": dict(zip(["p25", "p50", "p75"], pct(fits[:, 1], [25, 50, 75]))),
        "beta_per_s": dict(zip(["p25", "p50", "p75"], pct(fits[:, 2], [25, 50, 75]))),
        "mu_per_s": dict(zip(["p25", "p50", "p75"], pct(fits[:, 0], [25, 50, 75]))),
    } if len(fits) else None

    return {
        "inter_arrival_s": dict(zip(["p50", "p90", "p99"], pct(ia, [50, 90, 99])), mean=mean, sd=sd),
        "same_millisecond_share": float(np.mean(ia == 0)),
        "burstiness_B": (sd - mean) / (sd + mean),
        "ticks_per_active_minute_by_utc_hour": per_min_by_hour,
        "hawkes": hawkes,
    }


def bucket_returns(t, mid, seg, bucket_ms):
    b = t // bucket_ms
    last = np.flatnonzero(np.diff(np.append(b, b[-1] + 1)) != 0)  # last tick of each bucket
    bb, mm, ss = b[last], mid[last], seg[last]
    ok = (np.diff(bb) == 1) & (ss[1:] == ss[:-1])
    r = np.log(mm[1:] / mm[:-1])
    grid = pd.Series(np.nan, index=np.arange(bb[0], bb[-1] + 1))
    grid.loc[bb[1:][ok]] = r[ok]
    return grid


def vol_tail_stats(t, mid, seg):
    r1 = bucket_returns(t, mid, seg, 60_000)
    r5 = bucket_returns(t, mid, seg, 300_000)
    a1 = r1.abs()
    clustering = {f"lag_{L}min": float(a1.autocorr(L)) for L in (1, 5, 30, 60)}

    def tails(g):
        x = g.dropna().to_numpy()
        q = pct(x, [0.1, 99.9])
        return {
            "n": int(x.size),
            "sd_bps": float(x.std() * 1e4),
            "excess_kurtosis": float(kurtosis(x, fisher=True)),
            "q0.1%_bps": q[0] * 1e4,
            "q99.9%_bps": q[1] * 1e4,
        }

    return clustering, {"r_1min": tails(r1), "r_5min": tails(r5)}


def micro_stats(bid, mid, seg, inc):
    same = seg[1:] == seg[:-1]
    dmid = np.diff(mid)[same]
    both = same[1:] & same[:-1]
    d_all = np.diff(mid)
    x, y = d_all[:-1][both], d_all[1:][both]
    bounce_all = float(np.corrcoef(x, y)[0, 1])
    nz = (x != 0) & (y != 0)
    bounce_nz = float(np.corrcoef(x[nz], y[nz])[0, 1])
    steps = np.rint(np.abs(np.diff(bid)[same]) / inc).astype(np.int64)
    bins = {"0": steps == 0}
    for k in range(1, 6):
        bins[str(k)] = steps == k
    bins["6-10"] = (steps >= 6) & (steps <= 10)
    bins["11-20"] = (steps >= 11) & (steps <= 20)
    bins[">20"] = steps > 20
    nonzero = steps[steps > 0]
    return {
        "zero_mid_change_share": float(np.mean(dmid == 0)),
        "bounce_lag1_autocorr_all_ticks": bounce_all,
        "bounce_lag1_autocorr_nonzero_changes": bounce_nz,
        "bid_step_share_in_inc": {k: float(v.mean()) for k, v in bins.items()},
        "bid_step_nonzero_p50_p90_p99_inc": pct(nonzero, [50, 90, 99]),
    }


def break_stats(t, mid, spread, ny_minute, med_spread, n_days):
    dt = np.diff(t)
    daily = np.flatnonzero((dt > GAP_SPLIT_MS) & (dt <= WEEKEND_GAP_MS))
    weekend = np.flatnonzero(dt > WEEKEND_GAP_MS)
    daily_out = {
        "count": int(len(daily)),
        "per_trading_day": len(daily) / n_days,
        "duration_min": dict(zip(["p50", "p90"], pct(dt[daily] / 60_000, [50, 90]))),
        "start_ny_time_mode": None,
    }
    if len(daily):
        starts = ny_minute[daily]
        vals, cnt = np.unique(starts, return_counts=True)
        m = int(vals[np.argmax(cnt)])
        daily_out["start_ny_time_mode"] = f"{m // 60:02d}:{m % 60:02d}"

    gaps_spread, gaps_bps, reopen_ratio, reopen_utc = [], [], [], []
    for i in weekend:
        before, after = mid[i], mid[i + 1]
        gaps_spread.append((after - before) / med_spread)
        gaps_bps.append(math.log(after / before) * 1e4)
        j = np.searchsorted(t, t[i + 1] + 600_000)
        reopen_ratio.append(float(np.median(spread[i + 1:j])) / med_spread)
        d = datetime.fromtimestamp(t[i + 1] / 1000, tz=timezone.utc)
        reopen_utc.append(f"{d:%a %H:%M}")
    ag = np.abs(np.asarray(gaps_spread))
    return daily_out, {
        "count": int(len(weekend)),
        "abs_gap_in_median_spreads": dict(zip(["p50", "p90", "max"], pct(ag, [50, 90, 100]))),
        "abs_gap_bps": dict(zip(["p50", "p90", "max"], pct(np.abs(np.asarray(gaps_bps)), [50, 90, 100]))),
        "up_share": float(np.mean(np.asarray(gaps_spread) > 0)) if len(weekend) else None,
        "reopen_spread_ratio": dict(zip(["p50", "p90"], pct(np.asarray(reopen_ratio), [50, 90]))),
        "reopen_times_utc": sorted(set(reopen_utc)),
    }


# ---------------------------------------------------------------- main

def compute(instrument: str, paths: list[Path]) -> dict:
    df = load(paths)
    bad = int((df.ask < df.bid).sum())
    df = df[df.ask >= df.bid]
    t = df.time_msc.to_numpy(np.int64)
    bid = df.bid.to_numpy(np.float64)
    ask = df.ask.to_numpy(np.float64)
    mid = (bid + ask) / 2
    spread = ask - bid
    inc = infer_increment(bid)

    gap = np.concatenate([[0], np.diff(t)])
    seg = np.cumsum(gap > GAP_SPLIT_MS)
    hour = ((t // 3_600_000) % 24).astype(np.int64)
    ny = pd.to_datetime(t, unit="ms", utc=True).tz_convert("America/New_York")
    ny_minute = (ny.hour * 60 + ny.minute).to_numpy()
    offset = ((ny_minute - ROLLOVER_NY_MINUTE + 720) % 1440) - 720
    day_id = (t // 86_400_000)
    n_days = len(np.unique(day_id))

    overall, by_hour, by_session, _ = spread_stats(spread, hour, inc)
    clustering, tails = vol_tail_stats(t, mid, seg)
    daily, weekend = break_stats(t, mid, spread, ny_minute, overall["p50"], n_days)

    return {
        "instrument": instrument,
        "sources": [p.name for p in paths],
        "period_utc": [
            datetime.fromtimestamp(t[0] / 1000, tz=timezone.utc).isoformat(timespec="seconds"),
            datetime.fromtimestamp(t[-1] / 1000, tz=timezone.utc).isoformat(timespec="seconds"),
        ],
        "n_ticks": int(len(t)),
        "dropped_crossed_quotes": bad,
        "trading_days": n_days,
        "price_increment_inc": inc,
        "spread": {"overall": overall, "by_utc_hour": by_hour, "by_session": by_session},
        "rollover": rollover_stats(spread, offset, day_id, inc),
        "spread_spikes": spike_stats(t, spread, seg, offset, n_days),
        "arrivals": arrival_stats(t, seg, hour),
        "volatility_clustering_abs_r1min_autocorr": clustering,
        "tails": tails,
        "microstructure": micro_stats(bid, mid, seg, inc),
        "daily_breaks": daily,
        "weekend_gaps": weekend,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--instrument", required=True)
    ap.add_argument("--input", required=True, action="append", type=Path)
    ap.add_argument("--label", help="dataset key in the output (default: instrument + period)")
    ap.add_argument("--out", type=Path, default=Path(__file__).with_name("targets.json"))
    args = ap.parse_args()

    entry = rnd(compute(args.instrument, args.input))
    label = args.label or f"{args.instrument}_{entry['period_utc'][0][:10]}_{entry['period_utc'][1][:10]}"

    doc = {"schema_version": SCHEMA_VERSION, "definitions": DEFINITIONS, "datasets": {}}
    if args.out.exists():
        doc = json.loads(args.out.read_text())
        doc["definitions"] = DEFINITIONS
    doc["generated_by"] = "calibration/compute_targets.py"
    doc["datasets"][label] = entry
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(doc, indent=2) + "\n")
    print(f"wrote {label} -> {args.out}")


if __name__ == "__main__":
    main()
