"""
07_robustness.py
================
Robustness checks for the state-quarter panel and the employer survival
model in 03_analysis.py.

Part A (state-quarter panel, runs on state_quarter_panel.csv alone)
    A1. Two-way fixed effects (state + calendar quarter), CA lags 1-4,
        lagged RC count.
    A2. Reverse direction: CA count on lagged RC counts.
    A3. Poisson pseudo-maximum likelihood (PPML) with state and calendar
        quarter fixed effects.
    A4. Lag-1 allegation theme counts with the total lag-1 CA count.
    A5. National interrupted time series with Newey-West standard errors.

Part B (employer file, needs combined_panel.csv)
    B1. Cox model with 95% confidence intervals for every hazard ratio.
    B2. Proportional hazards test (scaled Schoenfeld residuals).
    B3. Discrimination x admin period interaction.
    B4. Missing employee count: indicator model and complete-case model.
    B5. Burn-in: drop employers whose first CA charge was filed in 2013.
    B6. Event counts behind the Cemex difference-in-differences.

Requirements:
    pip install pandas numpy scipy statsmodels linearmodels lifelines

Usage:
    python 07_robustness.py --panel_path data/panel/state_quarter_panel.csv
    python 07_robustness.py --panel_path data/panel/state_quarter_panel.csv \
                            --case_path  data/cleaned/combined_panel.csv
"""

import argparse
import re
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from linearmodels.panel import PanelOLS

warnings.filterwarnings("ignore")

ADMIN_PERIODS = ["1_Pro-Labor_Expansion", "2_Employer-Favorable",
                 "3_Labor_Restoration", "4_Cemex_Era"]
PERIOD_DUMMIES = {"2_Employer-Favorable": "p2", "3_Labor_Restoration": "p3",
                  "4_Cemex_Era": "p4"}
THEMES = ["n_discrimination", "n_coercive_rules", "n_bargaining", "n_retaliation"]


def banner(title: str) -> None:
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def show(res, names) -> None:
    for v in names:
        print(f"  {v:<22} b = {res.params[v]: .4f}  se = {res.std_errors[v]:.4f}  "
              f"p = {res.pvalues[v]:.3f}")


# ============================================================
# Part A. State-quarter panel
# ============================================================
def prepare_panel(panel: pd.DataFrame) -> pd.DataFrame:
    df = panel.sort_values(["state", "quarter"]).copy()
    g = df.groupby("state")
    for k in range(1, 5):
        df[f"ca_l{k}"] = g["ca_count"].shift(k)
        df[f"rc_l{k}"] = g["rc_count"].shift(k)
    for t in THEMES:
        df[f"{t}_l1"] = g[t].shift(1)
    df["t"] = pd.Categorical(df["quarter"]).codes
    return df


def twfe(df: pd.DataFrame, dep: str, cols: list) -> object:
    d = df.dropna(subset=[dep] + cols).set_index(["state", "t"])
    return PanelOLS(d[dep], d[cols], entity_effects=True, time_effects=True,
                    drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)


def run_panel_robustness(panel: pd.DataFrame) -> None:
    df = prepare_panel(panel)
    ca_lags = ["ca_l1", "ca_l2", "ca_l3", "ca_l4"]

    banner("A1. Two-way FE: RC on CA lags 1-4 + RC lag 1")
    res = twfe(df, "rc_count", ca_lags + ["rc_l1"])
    print(f"  N = {res.nobs:,}")
    show(res, ca_lags + ["rc_l1"])

    banner("A2. Reverse direction, two-way FE: CA on RC lags 1-4 + CA lag 1")
    rc_lags = ["rc_l1", "rc_l2", "rc_l3", "rc_l4"]
    res = twfe(df, "ca_count", rc_lags + ["ca_l1"])
    print(f"  N = {res.nobs:,}")
    show(res, rc_lags + ["ca_l1"])

    banner("A3. PPML, state + calendar quarter FE (rate ratios per 100 cases)")
    d = df.dropna(subset=["rc_count"] + ca_lags + ["rc_l1"]).copy()
    for v in ca_lags + ["rc_l1"]:
        d[f"{v}_100"] = d[v] / 100.0
    form = ("rc_count ~ ca_l1_100 + ca_l2_100 + ca_l3_100 + ca_l4_100 + rc_l1_100"
            " + C(state) + C(quarter)")
    m = smf.glm(form, data=d, family=sm.families.Poisson()).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(d["state"])[0]})
    print(f"  N = {int(m.nobs):,}")
    for v in ["ca_l1_100", "ca_l2_100", "ca_l3_100", "ca_l4_100", "rc_l1_100"]:
        print(f"  {v:<22} IRR = {np.exp(m.params[v]):.3f}  p = {m.pvalues[v]:.3f}")

    banner("A4. Two-way FE: lag-1 theme counts, with and without total CA lag 1")
    themes_l1 = [f"{t}_l1" for t in THEMES]
    res = twfe(df, "rc_count", themes_l1 + ["rc_l1"])
    print(f"  Without total CA (N = {res.nobs:,})")
    show(res, themes_l1)
    res = twfe(df, "rc_count", themes_l1 + ["ca_l1", "rc_l1"])
    print(f"  With total CA (N = {res.nobs:,})")
    show(res, themes_l1 + ["ca_l1"])

    banner("A5. National interrupted time series, Newey-West (4 lags)")
    nat = (df.groupby("quarter")
             .agg(rc=("rc_count", "sum"), ca=("ca_count", "sum"),
                  period=("admin_period", "first"), qtr=("qtr_num", "first"))
             .reset_index())
    nat["time"] = np.arange(len(nat))
    for p, name in PERIOD_DUMMIES.items():
        start = nat.index[nat["period"] == p].min()
        nat[f"{name}_level"] = (nat.index >= start).astype(int)
        nat[f"{name}_slope"] = np.clip(nat["time"] - start, 0, None)
    terms = ["time"] + [f"{n}_{s}" for n in PERIOD_DUMMIES.values()
                        for s in ("level", "slope")]
    for dep in ["rc", "ca"]:
        m = smf.ols(f"{dep} ~ {' + '.join(terms)} + C(qtr)", data=nat).fit(
            cov_type="HAC", cov_kwds={"maxlags": 4})
        print(f"  Outcome: national {dep.upper()} count per quarter (N = {int(m.nobs)})")
        for v in terms:
            print(f"    {v:<14} b = {m.params[v]: 8.2f}  p = {m.pvalues[v]:.3f}")


# ============================================================
# Part B. Employer survival model
# ============================================================
def has_pattern(text, pattern) -> int:
    return int(bool(re.search(pattern, str(text), re.IGNORECASE))) if pd.notna(text) else 0


def build_survival(cases: pd.DataFrame) -> pd.DataFrame:
    """Same construction as run_survival_analysis in 03_analysis.py."""
    cases = cases.copy()
    cases["employer_key"] = (cases["Case Name"].str.strip().str.upper() + "|"
                             + cases["state"].str.strip())
    ca = cases[cases["case_subtype"] == "CA"].sort_values("Date Filed")
    rc = cases[cases["case_subtype"] == "RC"].sort_values("Date Filed")
    first_ca = ca.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed", "admin_period", "Allegations",
         "Employees on charge/petition"]
    ].rename(columns={"Date Filed": "ca_date", "admin_period": "ca_period",
                      "Allegations": "ca_allegations",
                      "Employees on charge/petition": "ca_employees"})
    first_rc = rc.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed"]].rename(columns={"Date Filed": "rc_date"})
    s = first_ca.merge(first_rc, on="employer_key", how="left")
    s["event"] = s["rc_date"].notna().astype(int)
    s["rc_date"] = s["rc_date"].fillna(pd.Timestamp("2025-09-30"))
    s["duration"] = (s["rc_date"] - s["ca_date"]).dt.days
    s = s[s["duration"] > 0].copy()
    s["duration_capped"] = s["duration"].clip(upper=1095)
    s.loc[s["duration"] > 1095, "event"] = 0

    a = s["ca_allegations"]
    s["is_retaliation"] = a.apply(lambda x: has_pattern(x, r"Retaliation|Discharge|Discipline"))
    s["is_coercive_rules"] = a.apply(lambda x: has_pattern(x, r"Coercive Rules"))
    s["is_bargaining"] = a.apply(lambda x: has_pattern(x, r"8\(a\)\(5\)"))
    s["is_discrimination"] = a.apply(lambda x: has_pattern(x, r"8\(a\)\(3\)"))
    s["is_surveillance"] = a.apply(lambda x: has_pattern(x, r"Surveillance"))
    s["n_allegations"] = a.str.count("\n").fillna(0) + 1
    s["size_missing"] = s["ca_employees"].isna().astype(int)
    s["ln_employees"] = np.log1p(s["ca_employees"].fillna(0))
    for p, name in PERIOD_DUMMIES.items():
        s[name] = (s["ca_period"] == p).astype(int)
    return s


BASE_COVARIATES = ["is_retaliation", "is_coercive_rules", "is_bargaining",
                   "is_discrimination", "is_surveillance", "n_allegations",
                   "ln_employees", "p2", "p3", "p4"]


def fit_cox(data: pd.DataFrame, covariates: list):
    from lifelines import CoxPHFitter
    d = data[["duration_capped", "event"] + covariates].dropna()
    cph = CoxPHFitter()
    cph.fit(d, duration_col="duration_capped", event_col="event")
    return cph, d


def print_hr(cph, names=None) -> None:
    cols = ["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]
    tab = cph.summary[cols]
    if names is not None:
        tab = tab.loc[names]
    for v, r in tab.iterrows():
        print(f"  {v:<26} HR = {r.iloc[0]:.2f}  95% CI [{r.iloc[1]:.2f}, {r.iloc[2]:.2f}]"
              f"  p = {r.iloc[3]:.3f}")


def run_survival_robustness(cases: pd.DataFrame) -> None:
    from lifelines.statistics import proportional_hazard_test

    s = build_survival(cases)
    print(f"\nEmployers: {len(s):,} | events: {int(s['event'].sum()):,} "
          f"({s['event'].mean() * 100:.2f}%) | size missing: {s['size_missing'].mean() * 100:.1f}%")

    banner("B1. Cox model with 95% confidence intervals")
    cph, d = fit_cox(s, BASE_COVARIATES)
    print(f"  N = {len(d):,}, events = {int(d['event'].sum()):,}")
    print_hr(cph)

    banner("B2. Proportional hazards test (rank time transform)")
    ph = proportional_hazard_test(cph, d, time_transform="rank")
    for v, r in ph.summary.iterrows():
        name = v if isinstance(v, str) else v[0]
        print(f"  {name:<26} chi2 = {r['test_statistic']:7.2f}  p = {r['p']:.3f}")

    banner("B2b. Time-varying effects: early vs. late follow-up, strata by period")
    split_day = 180
    rows = []
    for r in d.assign(ca_period=s.loc[d.index, "ca_period"]).itertuples(index=False):
        dur, ev = r.duration_capped, r.event
        base = {c: getattr(r, c) for c in BASE_COVARIATES if c not in PERIOD_DUMMIES.values()}
        base["ca_period"] = r.ca_period
        if dur <= split_day:
            rows.append({**base, "start": 0, "stop": dur, "event": ev, "late": 0})
        else:
            rows.append({**base, "start": 0, "stop": split_day, "event": 0, "late": 0})
            rows.append({**base, "start": split_day, "stop": dur, "event": ev, "late": 1})
    ep = pd.DataFrame(rows)
    ep["id"] = 0
    tv_terms = ["is_discrimination", "is_bargaining", "ln_employees"]
    for c in tv_terms:
        ep[f"{c}_late"] = ep[c] * ep["late"]
    from lifelines import CoxTimeVaryingFitter
    ctv = CoxTimeVaryingFitter()
    cols = ([c for c in BASE_COVARIATES if c not in PERIOD_DUMMIES.values()]
            + [f"{c}_late" for c in tv_terms])
    ep["id"] = (ep["start"] == 0).cumsum()
    ctv.fit(ep[["id", "start", "stop", "event", "ca_period"] + cols], id_col="id",
            event_col="event", start_col="start", stop_col="stop", strata=["ca_period"])
    print(f"  Split at day {split_day}; baseline hazard stratified by admin period")
    summ = ctv.summary
    for c in tv_terms:
        b_early = summ.loc[c, "coef"]
        b_diff = summ.loc[f"{c}_late", "coef"]
        p_diff = summ.loc[f"{c}_late", "p"]
        v = pd.DataFrame(np.asarray(ctv.variance_matrix_), index=summ.index,
                         columns=summ.index)
        se_late = np.sqrt(v.loc[c, c] + v.loc[f"{c}_late", f"{c}_late"]
                          + 2 * v.loc[c, f"{c}_late"])
        b_late = b_early + b_diff
        lo_e, hi_e = summ.loc[c, "exp(coef) lower 95%"], summ.loc[c, "exp(coef) upper 95%"]
        print(f"  {c:<22} HR days 1-{split_day} = {np.exp(b_early):.2f} [{lo_e:.2f}, {hi_e:.2f}]"
              f"  HR after = {np.exp(b_late):.2f} [{np.exp(b_late - 1.96 * se_late):.2f},"
              f" {np.exp(b_late + 1.96 * se_late):.2f}]  p(change) = {p_diff:.3f}")

    banner("B3. Discrimination x admin period interaction")
    s2 = s.copy()
    inter = []
    for name in PERIOD_DUMMIES.values():
        s2[f"disc_x_{name}"] = s2["is_discrimination"] * s2[name]
        inter.append(f"disc_x_{name}")
    cph_i, d_i = fit_cox(s2, BASE_COVARIATES + inter)
    print_hr(cph_i, ["is_discrimination"] + inter)
    full_ll = cph_i.log_likelihood_
    lr = 2 * (full_ll - cph.log_likelihood_)
    from scipy import stats
    print(f"  Likelihood-ratio test of the three interactions: chi2 = {lr:.2f}, "
          f"df = 3, p = {stats.chi2.sf(lr, 3):.4f}")

    banner("B4. Missing employee count")
    cph_m, _ = fit_cox(s, BASE_COVARIATES + ["size_missing"])
    print("  With a missing-size indicator:")
    print_hr(cph_m, ["is_discrimination", "ln_employees", "size_missing"])
    cc = s[s["size_missing"] == 0]
    cph_c, d_c = fit_cox(cc, BASE_COVARIATES)
    print(f"  Complete cases only (N = {len(d_c):,}):")
    print_hr(cph_c, ["is_discrimination", "ln_employees"])

    banner("B5. Burn-in: drop employers first charged in 2013")
    later = s[s["ca_date"] >= "2014-01-01"]
    cph_b, d_b = fit_cox(later, BASE_COVARIATES)
    print(f"  N = {len(d_b):,}, events = {int(d_b['event'].sum()):,}")
    print_hr(cph_b, ["is_discrimination", "is_bargaining", "is_retaliation"])


def run_did_event_counts(cases: pd.DataFrame) -> None:
    """Cell sizes for the Cemex difference-in-differences in 03_analysis.py."""
    banner("B6. Cemex difference-in-differences: cell sizes and events")
    cases = cases.copy()
    cases["employer_key"] = (cases["Case Name"].str.strip().str.upper() + "|"
                             + cases["state"].str.strip())
    ca = cases[cases["case_subtype"] == "CA"].sort_values("Date Filed")
    rc = cases[cases["case_subtype"] == "RC"].sort_values("Date Filed")
    first_ca = ca.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed", "Allegations"]].rename(columns={"Date Filed": "ca_date"})
    first_rc = rc.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed"]].rename(columns={"Date Filed": "rc_date"})
    df = first_ca.merge(first_rc, on="employer_key", how="left")
    gap = (df["rc_date"] - df["ca_date"]).dt.days
    df["event"] = (df["rc_date"].notna() & (gap > 0) & (gap <= 180)).astype(int)
    df["disc"] = df["Allegations"].str.contains(r"8\(a\)\(3\)", na=False).astype(int)
    pre = df[(df["ca_date"] >= "2022-08-25") & (df["ca_date"] <= "2023-08-24")].assign(post=0)
    post = df[(df["ca_date"] >= "2023-08-25") & (df["ca_date"] <= "2024-08-24")].assign(post=1)
    d = pd.concat([pre, post])
    tab = d.groupby(["post", "disc"])["event"].agg(employers="size", events="sum")
    tab["rate_pct"] = tab["events"] / tab["employers"] * 100
    print(tab.to_string())


def main() -> None:
    parser = argparse.ArgumentParser(description="Robustness checks")
    parser.add_argument("--panel_path", default="data/panel/state_quarter_panel.csv")
    parser.add_argument("--case_path", default=None)
    args = parser.parse_args()

    run_panel_robustness(pd.read_csv(args.panel_path))
    if args.case_path:
        cases = pd.read_csv(args.case_path, low_memory=False,
                            parse_dates=["Date Filed", "Date Closed"])
        run_survival_robustness(cases)
        run_did_event_counts(cases)
    else:
        print("\nNo --case_path given: Part B (employer file) skipped.")


if __name__ == "__main__":
    main()
