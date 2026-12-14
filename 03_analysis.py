"""
03_analysis.py
==============
Statistical analysis pipeline: panel regression, survival analysis,
prior-ULP history, Cemex difference-in-differences, and Hansen
threshold regression.

Input : data/panel/state_quarter_panel.csv (or merged_panel.csv to add the
        QWI models), data/cleaned/combined_panel.csv
Output: model summaries printed to stdout

Requirements:
    pip install pandas numpy scipy linearmodels lifelines

Usage:
    python 03_analysis.py \
        --panel_path data/panel/state_quarter_panel.csv \
        --case_path  data/cleaned/combined_panel.csv
"""

import argparse
import re
import warnings

import numpy as np
import pandas as pd
from linearmodels.panel import PanelOLS
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import logrank_test
from numpy.linalg import lstsq
from scipy import stats

warnings.filterwarnings("ignore")

ADMIN_PERIODS = ["1_Pro-Labor_Expansion", "2_Employer-Favorable", "3_Labor_Restoration", "4_Cemex_Era"]


# ============================================================
# A. Panel Fixed-Effects Regression
# ============================================================
def run_panel_regressions(panel: pd.DataFrame) -> None:
    """
    Fixed-effects panel regressions of RC petitions on lagged ULP activity.

    Model 1 and Model 2 use only NLRB variables and run on every panel.
    Model 5 and Model 6 need the Census QWI columns from merged_panel.csv
    and are skipped when those columns are absent.
    """
    df = panel.sort_values(["state", "quarter"]).copy()
    for col in ["n_coercive_rules", "n_discrimination", "n_bargaining"]:
        df[f"{col}_lag1"] = df.groupby("state")[col].shift(1)
    df = df.dropna(subset=["ca_count_lag1"]).copy()
    df["quarter_idx"] = pd.Categorical(df["quarter"]).codes
    df = df.set_index(["state", "quarter_idx"])

    # Admin period + seasonal dummies
    df["is_trump"] = (df["admin_period"] == "2_Employer-Favorable").astype(int)
    df["is_biden_precemex"] = (df["admin_period"] == "3_Labor_Restoration").astype(int)
    df["is_postcemex"] = (df["admin_period"] == "4_Cemex_Era").astype(int)
    for q in [1, 2, 3]:
        df[f"Q{q}"] = (df["qtr_num"] == q).astype(int)

    seasonal = ["Q1", "Q2", "Q3"]
    regime = ["is_trump", "is_biden_precemex", "is_postcemex"]

    def fit(dep, cols, data):
        exog = data[cols + regime + seasonal].copy()
        exog.insert(0, "const", 1)
        return PanelOLS(data[dep], exog, entity_effects=True).fit(
            cov_type="clustered", cluster_entity=True
        )

    # --- Model 1: CA lags only ---
    print("=" * 70)
    print("MODEL 1: FE — CA Lag → RC Count")
    print("=" * 70)
    m1_vars = ["ca_count_lag1", "ca_count_lag2", "ca_count_lag4"]
    res1 = fit("rc_count", m1_vars, df.dropna(subset=m1_vars))
    print(res1.summary.tables[1])

    # --- Model 2: allegation theme lags (no total CA control) ---
    print("\n" + "=" * 70)
    print("MODEL 2: FE — Allegation Theme Lags → RC Count")
    print("=" * 70)
    m2_vars = ["n_discrimination_lag1", "n_coercive_rules_lag1",
               "n_bargaining_lag1", "n_retaliation_lag1"]
    res2 = fit("rc_count", m2_vars, df.dropna(subset=m2_vars))
    print(res2.summary.tables[1])

    # --- Model 2b: theme lags plus total CA lag (robustness) ---
    print("\n" + "=" * 70)
    print("MODEL 2b: FE — Theme Lags + CA(t-1) → RC Count")
    print("=" * 70)
    res2b = fit("rc_count", ["ca_count_lag1"] + m2_vars, df.dropna(subset=m2_vars))
    print(res2b.summary.tables[1])

    if "earn_yoy" not in df.columns:
        print("\nQWI columns not found — Models 5 and 6 skipped.")
        return

    # --- Model 5: Full model (CA + QWI + Theme lags) ---
    print("\n" + "=" * 70)
    print("MODEL 5: FE — Full Model (CA + QWI + Themes → RC)")
    print("=" * 70)
    df["earn_yoy_lag1"] = df.groupby(level="state")["earn_yoy"].shift(1)
    df["turnover_lag1"] = df.groupby(level="state")["turnover_all"].shift(1)
    theme_vars = ["n_retaliation_lag1", "n_coercive_rules_lag1", "n_discrimination_lag1"]
    qwi_vars = ["earn_yoy_lag1", "turnover_lag1"]
    m5_vars = ["ca_count_lag1"] + qwi_vars + theme_vars
    res5 = fit("rc_count", m5_vars, df.dropna(subset=m5_vars))
    print(res5.summary.tables[1])

    # --- Model 6: QWI → CA ---
    print("\n" + "=" * 70)
    print("MODEL 6: FE — Labor Market → CA (ULP)")
    print("=" * 70)
    res6 = fit("ca_count", qwi_vars, df.dropna(subset=qwi_vars))
    print(res6.summary.tables[1])

    # --- Summary ---
    print("\n" + "=" * 70)
    print("MODEL COMPARISON")
    print("=" * 70)
    print(f"  Model 1 (CA lags):       Within-R² = {res1.rsquared_within:.4f}")
    print(f"  Model 2 (Themes):        Within-R² = {res2.rsquared_within:.4f}")
    print(f"  Model 5 (Full):          Within-R² = {res5.rsquared_within:.4f}")
    print(f"  Model 6 (QWI → CA):      Within-R² = {res6.rsquared_within:.4f}")


# ============================================================
# B. Survival Analysis
# ============================================================
def run_survival_analysis(cases: pd.DataFrame) -> None:
    """Kaplan-Meier + Cox PH for CA → RC transition."""
    print("\n\n" + "=" * 70)
    print("SURVIVAL ANALYSIS: CA → RC Transition")
    print("=" * 70)

    cases["employer_key"] = (
        cases["Case Name"].str.strip().str.upper() + "|" + cases["state"].str.strip()
    )

    ca = cases[cases["case_subtype"] == "CA"].sort_values("Date Filed")
    rc = cases[cases["case_subtype"] == "RC"].sort_values("Date Filed")

    # First CA and first RC per employer
    first_ca = ca.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed", "admin_period", "Allegations", "Employees on charge/petition"]
    ].rename(columns={
        "Date Filed": "ca_date", "admin_period": "ca_period",
        "Allegations": "ca_allegations", "Employees on charge/petition": "ca_employees",
    })

    first_rc = rc.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed", "Reason Closed"]
    ].rename(columns={"Date Filed": "rc_date", "Reason Closed": "rc_outcome"})

    surv = first_ca.merge(first_rc, on="employer_key", how="left")
    surv["event"] = surv["rc_date"].notna().astype(int)
    surv["rc_date"] = surv["rc_date"].fillna(pd.Timestamp("2025-09-30"))
    surv["duration"] = (surv["rc_date"] - surv["ca_date"]).dt.days
    surv = surv[surv["duration"] > 0]
    surv["duration_capped"] = surv["duration"].clip(upper=1095)
    surv.loc[surv["duration"] > 1095, "event"] = 0

    print(f"\nDataset: {len(surv):,} employers, {surv['event'].sum():,} events ({surv['event'].mean()*100:.1f}%)")

    # Kaplan-Meier
    print(f"\n--- Kaplan-Meier by Admin Period ---")
    kmf = KaplanMeierFitter()
    for period in ADMIN_PERIODS:
        sub = surv[surv["ca_period"] == period]
        kmf.fit(sub["duration_capped"], sub["event"], label=period)
        s90, s365 = kmf.predict(90), kmf.predict(365)
        print(f"  {period:25s}: n={len(sub):>5,} | S(90d)={s90:.3f} | S(365d)={s365:.3f}")

    # Log-rank tests
    print(f"\n--- Log-Rank Tests ---")
    for i in range(len(ADMIN_PERIODS)):
        for j in range(i + 1, len(ADMIN_PERIODS)):
            g1 = surv[surv["ca_period"] == ADMIN_PERIODS[i]]
            g2 = surv[surv["ca_period"] == ADMIN_PERIODS[j]]
            result = logrank_test(
                g1["duration_capped"], g2["duration_capped"], g1["event"], g2["event"]
            )
            sig = "***" if result.p_value < 0.001 else "**" if result.p_value < 0.01 else "*" if result.p_value < 0.05 else "n.s."
            print(f"  {ADMIN_PERIODS[i]:25s} vs {ADMIN_PERIODS[j]:25s}: p={result.p_value:.4f} {sig}")

    # Cox PH
    print(f"\n--- Cox Proportional Hazards ---")

    def has_pattern(text, pattern):
        return int(bool(re.search(pattern, str(text), re.IGNORECASE))) if pd.notna(text) else 0

    surv["is_retaliation"] = surv["ca_allegations"].apply(
        lambda x: has_pattern(x, r"Retaliation|Discharge|Discipline")
    )
    surv["is_coercive_rules"] = surv["ca_allegations"].apply(
        lambda x: has_pattern(x, r"Coercive Rules")
    )
    surv["is_bargaining"] = surv["ca_allegations"].apply(
        lambda x: has_pattern(x, r"8\(a\)\(5\)")
    )
    surv["is_discrimination"] = surv["ca_allegations"].apply(
        lambda x: has_pattern(x, r"8\(a\)\(3\)")
    )
    surv["is_surveillance"] = surv["ca_allegations"].apply(
        lambda x: has_pattern(x, r"Surveillance")
    )
    surv["n_allegations"] = surv["ca_allegations"].str.count("\n").fillna(0) + 1
    surv["ln_employees"] = np.log1p(surv["ca_employees"].fillna(0))
    surv["is_trump"] = (surv["ca_period"] == "2_Employer-Favorable").astype(int)
    surv["is_biden_precemex"] = (surv["ca_period"] == "3_Labor_Restoration").astype(int)
    surv["is_postcemex"] = (surv["ca_period"] == "4_Cemex_Era").astype(int)

    cox_vars = [
        "is_retaliation", "is_coercive_rules", "is_bargaining",
        "is_discrimination", "is_surveillance", "n_allegations",
        "ln_employees", "is_trump", "is_biden_precemex", "is_postcemex",
    ]
    cox_data = surv[["duration_capped", "event"] + cox_vars].dropna()

    cph = CoxPHFitter()
    cph.fit(cox_data, duration_col="duration_capped", event_col="event")
    cph.print_summary(columns=["coef", "exp(coef)", "se(coef)", "p"])

    print(f"\nConcordance Index: {cph.concordance_index_:.4f}")

    # Discrimination hazard ratio within each admin period
    print(f"\n--- Discrimination HR by Admin Period (case-level covariates) ---")
    for period in ADMIN_PERIODS:
        sub = cox_data[surv.loc[cox_data.index, "ca_period"] == period]
        cph_p = CoxPHFitter()
        cph_p.fit(sub[["duration_capped", "event"] + cox_vars[:7]],
                  duration_col="duration_capped", event_col="event")
        print(f"  {period:25s}: n={len(sub):>6,} | HR={cph_p.hazard_ratios_['is_discrimination']:.2f}")

    events = surv[surv["event"] == 1]
    print(f"\nMedian days from first CA to first RC (events within 3 years): "
          f"{events['duration'].median():.0f}")


# ============================================================
# B2. Prior ULP History of Petitioned Workplaces
# ============================================================
def run_prior_ulp_history(cases: pd.DataFrame) -> None:
    """Share of RC petitions preceded by a CA charge at the same employer within 3 years."""
    print("\n\n" + "=" * 70)
    print("PRIOR ULP HISTORY OF RC PETITIONS")
    print("=" * 70)
    key = cases["Case Name"].str.strip().str.upper() + "|" + cases["state"].str.strip()
    ca = pd.DataFrame({"k": key, "ca_date": cases["Date Filed"]})[cases["case_subtype"] == "CA"]
    rc = pd.DataFrame({"k": key, "rc_date": cases["Date Filed"]})[cases["case_subtype"] == "RC"]
    # Petitions from 2016 onward so every petition has a full 3-year lookback
    rc = rc[rc["rc_date"] >= "2016-01-01"]
    m = rc.merge(ca, on="k", how="left")
    m["prior"] = (m["ca_date"] < m["rc_date"]) & \
                 (m["ca_date"] >= m["rc_date"] - pd.Timedelta(days=1095))
    per_petition = m.groupby(["k", "rc_date"])["prior"].any()
    per_employer = m.groupby("k")["prior"].any()
    gaps = m[m["prior"]].assign(gap=lambda d: (d["rc_date"] - d["ca_date"]).dt.days)
    gap_recent = gaps.groupby(["k", "rc_date"])["gap"].min()
    print(f"  RC petitions with a CA in the prior 3 years : {per_petition.mean()*100:.1f}% "
          f"of {len(per_petition):,}")
    print(f"  RC employers with such a petition           : {per_employer.mean()*100:.1f}% "
          f"of {len(per_employer):,}")
    print(f"  Median days, most recent prior CA → RC      : {gap_recent.median():.0f}")


# ============================================================
# B3. Cemex Difference-in-Differences
# ============================================================
def run_regime_tests(cases: pd.DataFrame) -> None:
    """RC volume, certification rate, and Coercive Rules share by admin period."""
    print("\n\n" + "=" * 70)
    print("REGIME COMPARISON: RC VOLUME AND CERTIFICATION RATE")
    print("=" * 70)
    periods = sorted(cases["admin_period"].dropna().unique())
    rc = cases[cases["case_subtype"] == "RC"]
    ca = cases[cases["case_subtype"] == "CA"]
    monthly = rc.groupby(["admin_period", rc["Date Filed"].dt.to_period("M")]).size()
    for p in periods:
        sub = rc[rc["admin_period"] == p]
        closed = sub[sub["Status"] == "Closed"]
        cert = (closed["Reason Closed"] == "Certific. of Representative").mean() * 100
        cr = ca[ca["admin_period"] == p]["Allegations"].str.contains(
            "Coercive Rules", na=False).mean() * 100
        print(f"  {p:<25}: RC/month={monthly[p].mean():6.1f} | cert rate={cert:5.1f}% "
              f"| Coercive Rules={cr:4.1f}% of CA")
    kw = stats.kruskal(*[monthly[p].values for p in periods])
    closed = rc[rc["Status"] == "Closed"]
    table = pd.crosstab(closed["admin_period"],
                        closed["Reason Closed"] == "Certific. of Representative")
    chi = stats.chi2_contingency(table)
    print(f"  Kruskal-Wallis (monthly RC counts): p = {kw.pvalue:.2e}")
    print(f"  Chi-square (certification rate)   : p = {chi[1]:.2e}")
    yearly = rc.groupby(rc["Date Filed"].dt.year).size()
    print(f"  RC petitions 2021 → 2022          : {yearly[2021]:,} → {yearly[2022]:,} "
          f"({(yearly[2022] / yearly[2021] - 1) * 100:+.1f}%)")


def run_cemex_did(cases: pd.DataFrame, n_boot: int = 2000, seed: int = 20261214) -> None:
    """
    DiD on the 180-day CA → RC conversion rate, discrimination vs. no
    discrimination, matched 12-month windows on either side of Aug 25, 2023.
    Confidence interval from a state-clustered bootstrap.
    """
    print("\n\n" + "=" * 70)
    print("CEMEX DIFFERENCE-IN-DIFFERENCES")
    print("=" * 70)
    cases = cases.copy()
    cases["employer_key"] = (
        cases["Case Name"].str.strip().str.upper() + "|" + cases["state"].str.strip()
    )
    ca = cases[cases["case_subtype"] == "CA"].sort_values("Date Filed")
    rc = cases[cases["case_subtype"] == "RC"].sort_values("Date Filed")
    first_ca = ca.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed", "Allegations", "state"]
    ].rename(columns={"Date Filed": "ca_date"})
    first_rc = rc.groupby("employer_key").first().reset_index()[
        ["employer_key", "Date Filed"]
    ].rename(columns={"Date Filed": "rc_date"})
    df = first_ca.merge(first_rc, on="employer_key", how="left")
    gap = (df["rc_date"] - df["ca_date"]).dt.days
    df["y"] = (df["rc_date"].notna() & (gap > 0) & (gap <= 180)).astype(int) * 100
    df["disc"] = df["Allegations"].str.contains(r"8\(a\)\(3\)", na=False).astype(int)
    pre = df[(df["ca_date"] >= "2022-08-25") & (df["ca_date"] <= "2023-08-24")].assign(post=0)
    post = df[(df["ca_date"] >= "2023-08-25") & (df["ca_date"] <= "2024-08-24")].assign(post=1)
    d = pd.concat([pre, post])

    def did(x):
        r = x.groupby(["post", "disc"])["y"].mean()
        return (r[(1, 1)] - r[(0, 1)]) - (r[(1, 0)] - r[(0, 0)]), r

    est, rates = did(d)
    rng = np.random.default_rng(seed)
    groups = {s: g for s, g in d.groupby("state")}
    states = np.array(list(groups))
    boot = np.array([
        did(pd.concat([groups[s] for s in rng.choice(states, len(states))]))[0]
        for _ in range(n_boot)
    ])
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_val = 2 * min((boot <= 0).mean(), (boot >= 0).mean())
    print(f"  Pre-Cemex cohort n = {len(pre):,} | Cemex Era cohort n = {len(post):,}")
    for (pst, dsc), v in rates.items():
        print(f"  post={pst} discrimination={dsc}: {v:.3f}%")
    print(f"  DiD = {est:+.3f} pp | state-clustered bootstrap 95% CI "
          f"[{lo:+.3f}, {hi:+.3f}] | p = {p_val:.3f} ({n_boot} draws)")


# ============================================================
# C. Hansen Threshold Regression
# ============================================================
def run_hansen_threshold(panel: pd.DataFrame) -> None:
    """Grid-search threshold regression on CA lag → RC."""
    print("\n\n" + "=" * 70)
    print("HANSEN THRESHOLD REGRESSION")
    print("=" * 70)

    df = panel.dropna(subset=["ca_count_lag1", "rc_count"]).copy()
    df = df[df["ca_count_lag1"] > 0]

    threshold_var = "ca_count_lag1"
    dep_var = "rc_count"
    n = len(df)

    candidates = np.unique(
        np.percentile(df[threshold_var], np.arange(10, 91, 1)).astype(int)
    )

    results = []
    for gamma in candidates:
        low = df[df[threshold_var] <= gamma]
        high = df[df[threshold_var] > gamma]
        if len(low) < 30 or len(high) < 30:
            continue
        X_l = np.column_stack([np.ones(len(low)), low[threshold_var].values])
        X_h = np.column_stack([np.ones(len(high)), high[threshold_var].values])
        b_l, *_ = lstsq(X_l, low[dep_var].values, rcond=None)
        b_h, *_ = lstsq(X_h, high[dep_var].values, rcond=None)
        ssr = np.sum((low[dep_var].values - X_l @ b_l) ** 2) + \
              np.sum((high[dep_var].values - X_h @ b_h) ** 2)
        results.append({
            "gamma": gamma, "ssr": ssr,
            "n_low": len(low), "n_high": len(high),
            "slope_low": b_l[1], "slope_high": b_h[1],
        })

    res_df = pd.DataFrame(results)
    best = res_df.loc[res_df["ssr"].idxmin()]

    print(f"\n  Optimal threshold: CA(t-1) = {int(best['gamma'])} cases")
    print(f"  Low regime  (≤{int(best['gamma'])}): slope = {best['slope_low']:.4f}")
    print(f"  High regime (>{int(best['gamma'])}): slope = {best['slope_high']:.4f}")
    print(f"  Ratio: {best['slope_high']/best['slope_low']:.2f}×")

    # Per-period thresholds
    print(f"\n--- Threshold by Admin Period ---")
    for period in ADMIN_PERIODS:
        sub = df[df["admin_period"] == period]
        sub = sub[sub["ca_count_lag1"] > 0]
        if len(sub) < 60:
            continue
        cands = np.unique(np.percentile(sub["ca_count_lag1"], np.arange(15, 86, 2)).astype(int))
        best_ssr, best_g, best_slopes = np.inf, None, None
        for gamma in cands:
            lo, hi = sub[sub["ca_count_lag1"] <= gamma], sub[sub["ca_count_lag1"] > gamma]
            if len(lo) < 10 or len(hi) < 10:
                continue
            X_l = np.column_stack([np.ones(len(lo)), lo["ca_count_lag1"].values])
            X_h = np.column_stack([np.ones(len(hi)), hi["ca_count_lag1"].values])
            b_l, *_ = lstsq(X_l, lo["rc_count"].values, rcond=None)
            b_h, *_ = lstsq(X_h, hi["rc_count"].values, rcond=None)
            ssr = np.sum((lo["rc_count"].values - X_l @ b_l) ** 2) + \
                  np.sum((hi["rc_count"].values - X_h @ b_h) ** 2)
            if ssr < best_ssr:
                best_ssr, best_g, best_slopes = ssr, gamma, (b_l[1], b_h[1])
        if best_g:
            print(f"  {period:25s}: γ={best_g:>3} | ratio={best_slopes[1]/best_slopes[0]:.2f}×")


# ============================================================
# Main
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="Run all statistical analyses")
    parser.add_argument("--panel_path", default="data/panel/state_quarter_panel.csv")
    parser.add_argument("--case_path", default="data/cleaned/combined_panel.csv")
    args = parser.parse_args()

    panel = pd.read_csv(args.panel_path)
    cases = pd.read_csv(args.case_path, low_memory=False, parse_dates=["Date Filed", "Date Closed"])

    run_panel_regressions(panel)
    run_regime_tests(cases)
    run_survival_analysis(cases)
    run_prior_ulp_history(cases)
    run_cemex_did(cases)
    run_hansen_threshold(panel)


if __name__ == "__main__":
    main()
