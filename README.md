# Analyzing Labor-Relations Conflict & Representation Dynamics from NLRB Case Data (2013 Q1 – 2025 Q3)
-----

## Project Motivation

Collective bargaining is a labor relations event that no HR practitioner can afford to ignore, regardless of industry or geography. Watching South Korea’s semiconductor sector experience a sharp surge in union organizing activity raised a question I could not let go: can the workplace conditions associated with union representation petitions in the United States be detected and measured *before* a petition is filed, using publicly available data?

This project is my attempt to answer that question quantitatively. It is grounded entirely in official NLRB case records — government-sourced, reproducible, and verifiable. The intended audience includes labor relations practitioners, HR leaders, researchers, and policy analysts seeking an objective, early-warning compliance framework to address workplace grievances and reduce costly labor disputes.

-----

## Data Source

**Source:** [NLRB Advanced Search](https://www.nlrb.gov/search/case) — Official public case database 
**Records:** 267,170 cases after cleaning (**276,447** raw records across five download files)
**Period:** January 2, 2013 – September 30, 2025
**Scope:** All Unfair Labor Practice charges (CA, CB subtypes) and Representation petitions (RC subtype) filed in U.S. domestic jurisdictions

Every time a worker files a complaint against their employer (a “C-case”) or a union files a petition for a representation election (an “R-case”), the NLRB creates a permanent public record. This dataset captures every such record filed across the United States over a 12.75-year span.

-----

## Data Cleaning

NLRB case data covering January 2013 through September 2025 was downloaded from the NLRB Advanced Search portal as five CSV exports totaling 276,447 records.
From the merged dataset, only the three case subtypes directly relevant to the new-union organizing pipeline were retained: **CA** (employer unfair labor practices, 190,843 cases), **CB** (union unfair labor practices, 52,071 cases), and **RC** (union representation election petitions, 24,256 cases). The following subtypes were excluded because they represent fundamentally different labor relations processes that would introduce noise into the organizing maturity model — RD (decertification petitions filed to *remove* an existing union), RM (employer-initiated election petitions), UC (unit clarification, an administrative procedure for existing bargaining units), UD (deauthorization petitions), AC (amendment of certification), and WH (wage-hour cases).

Deduplication removed **728** rows whose case number already appeared in another download file, keeping one row per case number. Two cases filed under non-U.S. jurisdiction codes — SK (Saskatchewan, Canada) and AE (Armed Forces Europe) — were removed to restrict the analysis to domestic filings. Finally, 39 cases with negative `duration_days` values (Date Closed preceding Date Filed, a source data entry error in the NLRB system) and 2 open-status cases with erroneous closure dates were nullified rather than dropped, preserving the cases for non-duration analysis while preventing them from distorting survival models.

-----

## Column Dictionary

### Output File: `combined_panel.csv` (267,170 rows × 22 columns)

This is the case-level dataset. Each row is one NLRB case.

|Column |Description |
|------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|`Case Number` |Unique NLRB identifier in `RegionNum-SubtypeCode-SerialNum` format (e.g., 09-CA-271032) |
|`case_subtype` |Two-letter code extracted from Case Number: **CA** = employer unfair labor practice, **CB** = union unfair labor practice, **RC** = union representation petition |
|`Case Type` |Parent classification: **C** = Charge (ULP complaints), **R** = Representation (election-related petitions) |
|`Case Name` |Name of the charged employer or union |
|`Status` |Current case state: Closed, Open, Open-Blocked, or Inactive |
|`Date Filed` |Date the charge or petition was officially filed with the NLRB |
|`Date Closed` |Date the case was resolved (null for open cases) |
|`duration_days` |Calendar days from filing to closure; null for open cases or invalid date pairs |
|`Reason Closed` |Resolution method: Certification of Representative, Withdrawal, Dismissal, Informal Settlement, etc. |
|`admin_period` |Policy regime label based on filing date: `1_Pro-Labor_Expansion` (2013.01.01–2017.01.19), `2_Employer-Favorable` (2017.01.20–2021.01.19), `3_Labor_Restoration` (2021.01.20–2023.08.24), `4_Cemex_Era` (2023.08.25–2025.09.30) |
|`year` |Filing year |
|`year_month` |Filing year-month (e.g., 2023-08) for time series aggregation |
|`Region` |NLRB regional office with jurisdiction (e.g., “Region 10, Atlanta, Georgia”) |
|`region_num` |Numeric region code (1–34) extracted from the Region field |
|`City` |City where the employer facility is located |
|`state` |U.S. state or territory abbreviation |
|`Employees on charge/petition`|Number of workers involved in the charge or covered by the petition |
|`Allegations` |Free-text description of alleged violations, referencing specific NLRA sections (e.g., “8(a)(1) Concerted Activities (Retaliation, Discharge, Discipline)”). This field was parsed to create the allegation theme features used in regression models.|
|`Participants` |Contact details for charged parties, legal representatives, and petitioners. Not used in any analysis. |
|`Union` |Name of the union involved (populated primarily in RC and CB cases) |
|`Unit Sought` |Description of the bargaining unit in RC petitions |
|`Voters` |Number of eligible voters in representation elections (populated only for cases that reached the election stage) |

### Output File: `ulp_panel.csv` (242,914 rows)

Subset of `combined_panel.csv` containing only CA and CB cases (unfair labor practice charges). Same column structure.

### Output File: `rc_panel.csv` (24,256 rows)

Subset of `combined_panel.csv` containing only RC cases (union representation petitions). Same column structure.

### Output File: `state_quarter_panel.csv` (2,724 rows × 33 columns)

Aggregated panel dataset. Each row is one state in one calendar quarter. This is the primary analytical dataset for panel regression and threshold analysis.

|Column |Description |
|------------------------------------------|--------------------------------------------------------------------------|
|`state` |State abbreviation |
|`quarter` |Calendar quarter (e.g., 2023Q3) |
|`year`, `qtr_num` |Year and quarter number for seasonal controls |
|`admin_period` |Dominant policy regime for the quarter |
|`ca_count`, `cb_count`, `rc_count` |Number of CA, CB, and RC filings in that state-quarter |
|`ulp_total` |CA + CB combined count |
|`rc_certified` |Number of RC cases that resulted in union certification |
|`rc_cert_rate` |Certification rate (certified / closed RC cases) |
|`ca_employees`, `rc_employees` |Median worker count on charges/petitions |
|`ca_median_duration`, `rc_median_duration`|Median case processing time in days |
|`n_retaliation` |Count of CA cases alleging retaliation or discharge for concerted activity|
|`n_coercion` |Count alleging coercive statements, threats, or promises |
|`n_coercive_rules` |Count alleging unlawful workplace rules |
|`n_bargaining` |Count alleging Section 8(a)(5) refusal to bargain |
|`n_discrimination` |Count alleging Section 8(a)(3) discriminatory discipline or discharge |
|`n_surveillance` |Count alleging employer surveillance of union activity |
|`ca_multi_allege_pct` |Share of CA cases with multiple allegations (conflict intensity proxy) |
|`ca_count_lag1/2/4` |Lagged CA counts (1-quarter, 2-quarter, 4-quarter) |
|`ulp_total_lag1/2/4` |Lagged total ULP counts |
|`n_retaliation_lag1/2/4` |Lagged retaliation counts |
|`ca_yoy`, `rc_yoy` |Year-over-year percentage change in CA and RC counts |

-----

## Analysis Framework: The Organizing Maturity Model

We conceptualize the path to unionization as a four-stage pipeline. Each stage is observable in NLRB data:

    Level 1                 Level 2                Level 3          Level 4
    ULP Charge Filed   →    RC Petition Filed  →   Election Held →  Union Certified
    (Grievance expressed)   (Formal organizing)    (Voting stage)   (Contract begins)

The central research question is: **What quantitative factors predict whether a workplace progresses from Level 1 to Level 2?** In other words, when does simmering discontent (ULP filings) turn into organized action (a union election petition)?

|Period |Dates |Key Policy Characteristics |
|-----------------------|--------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------|
|**Pro-Labor Expansion**|Jan 2013 – Jan 2017 |Obama 2nd-term NLRB; Browning-Ferris joint-employer expansion; Purple Communications email organizing rights; broader worker protections |
|**Employer-Favorable** |Jan 2017 – Jan 2021 |Employer-favorable Board; narrowed joint-employer standards; restricted email organizing |
|**Labor Restoration** |Jan 2021 – Aug 2023 |Pro-labor Board appointments; enforcement expansion; case backlog growth |
|**Cemex Era** |Aug 2023 – Sept 2025|Cemex Construction doctrine adopted; mandatory bargaining orders for employer misconduct during elections; Stericycle overhaul of workplace rules standard|

-----

## Key Findings

### Finding 1: ULP Filings Are a Leading Indicator of Union Petitions

Panel fixed-effects regression shows that a one-unit increase in CA filings in the prior quarter predicts a 0.050-unit increase in RC petitions in the current quarter (p < .001), controlling for state fixed effects, seasonal patterns, and administrative regime. Two-quarter and four-quarter lags are also positive and significant (β=+0.021, p=.009; β=+0.027, p<.001), meaning ULP activity up to a year prior still predicts current organizing.

States experiencing a surge in employer-side ULP complaints today will see more union election petitions next quarter.

### Finding 2: Allegation Types and Organizing at the State-Quarter Level

The table shows a panel model with the four allegation-theme counts (prior quarter) as predictors, plus state fixed effects, seasonal dummies and regime dummies. Total CA volume is **not** in this model:

|Allegation Theme |Effect on RC Petitions |Interpretation |
|--------------------------------------------------|-----------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
|**Discrimination** (8(a)(3) violations) |β = +0.105 per case, p < .001|Strongest predictor in the theme-only model. Discrimination counts in one quarter predict elevated RC petition volume in the next. |
|**Coercive Rules** (unlawful workplace policies) |β = +0.098 per case, p = .20 |Directionally positive but not statistically significant. In the case-level Cox model it is also not significant (HR = 0.81, p = .07; see D2). |
|**Bargaining Refusal** (8(a)(5) violations) |β = +0.043, p = .095 |Marginally significant (p < .10). |
|**Retaliation** (discharge for concerted activity)|β = -0.009, p = .67 |Not significant in the state-quarter panel — retaliation cases concentrated at already-unionized workplaces make this a weak panel-level predictor, though the case-level Cox PH does capture a strong Selection Effect (see D2).|

**Adding total CA volume changes the picture.** When the prior-quarter CA count is added to the same model (Model 2b in `03_analysis.py`), the CA count is strongly positive (β = +0.128, p < .001) and the discrimination coefficient falls to +0.025 (p = .23, not significant). Bargaining (β = -0.081) and retaliation (β = -0.069) turn negative and significant (both p < .001), and Coercive Rules stays non-significant. At the state-quarter level, discrimination counts therefore predict RC volume mostly because they move with total CA volume.

**Practical takeaway for practitioners:** At the regional level, total CA volume is the signal to watch. The evidence that discrimination allegations matter on their own comes from the employer-level Cox model (Finding 4) and the exploratory DiD (Finding 7), not from this panel model. An internal audit of workplace policies remains valuable for compliance, and ensuring fair, non-discriminatory discipline is the highest-impact workplace-compliance and conflict-resolution lever.

### Finding 3: The Cemex Doctrine Changed the Landscape

The NLRB’s August 2023 *Cemex Construction* decision substantially altered the regulatory landscape. Our data shows:

|Metric |Pro-Labor Expansion|Employer-Favorable|Labor Restoration|Cemex Era|
|------------------------------------|-------------------|------------------|-----------------|---------|
|RC petitions per month |169 |131 |153 |**180** |
|Certification success rate |47.5% |51.4% |55.0% |**55.4%**|
|Coercive Rules allegations (% of CA)|6.6% |6.1% |8.9% |**11.5%**|

The Cemex Era regime has the highest petition volume, highest success rate, and highest prevalence of Coercive Rules allegations in the dataset. The differences across regimes are statistically significant (Kruskal-Wallis p < .001 for monthly volume; Chi-square p < .001 for certification rates). The Cemex Era certification rate is only 0.4 points above the Labor Restoration rate. Under this legal framework, the margin for error in labor relations compliance narrowed substantially — election-period misconduct can result in mandatory bargaining orders rather than re-run elections.

**2026 Legal Status Note.** Because this dataset covers filings through September 30, 2025, its findings reflect the legal environment before the 2026 appellate decisions below. Readers should check current law before applying the Cemex-era results.

- **Sixth Circuit — *Brown-Forman Corp. v. NLRB*, Nos. 24-2107/25-1060 (6th Cir. Mar. 6, 2026).** The court held that the Board exceeded its adjudicatory authority in creating the *Cemex* standard, so the standard "cannot serve as the basis for future orders," and it denied enforcement of a bargaining order that rested solely on *Cemex*. This decision binds only within the Sixth Circuit (Kentucky, Michigan, Ohio and Tennessee). Tennessee, which shows the largest Cemex-era increase in Finding 6 (+111%), and Kentucky (+65%) are both in this circuit.
- **Ninth Circuit — *Cemex Construction Materials Pacific, LLC v. NLRB*, No. 23-2302 (9th Cir. Apr. 21, 2026) (unpublished memorandum).** The court enforced the bargaining order in the original *Cemex* case on traditional *Gissel* grounds and expressly declined to rule on the validity of the new *Cemex* standard. The Supreme Court denied certiorari on October 19, 2026 (No. 26-225).
- **NLRB.** Outside the Sixth Circuit, the Board has continued to apply *Cemex*; for example, in *St. John's College*, 28-RM-337949 (Mar. 25, 2026), it declined to reconsider the framework.

Sources: [Sixth Circuit opinion (FindLaw)](https://caselaw.findlaw.com/court/us-6th-circuit/118202029.html); [Ninth Circuit memorandum (Justia)](https://law.justia.com/cases/federal/appellate-courts/ca9/23-2302/23-2302-2026-04-21.html); [Supreme Court docket summary, No. 26-225](https://supremecourt.report/cases/26-225.html); [Labor Relations Update on *St. John's College*](https://www.laborrelationsupdate.com/2026/04/cemex-survives-board-declines-chance-to-overturn-novel-representation-framework/).

### Finding 4: Discrimination Cases Are the Strongest Trigger for Organizing

Cox Proportional Hazards survival analysis tracked 80,705 employers from their first ULP charge to determine which factors accelerated or delayed a subsequent RC petition. Key findings:

|Factor |Hazard Ratio|Meaning |
|---------------------------------------|------------|------------------------------------------------------------------------------------------------------------------------------|
|**Discrimination allegation (8(a)(3))**|**1.69** |Employers charged with discriminatory discharge or discipline face a **69% higher hazard (rate)** of a first union petition at any point in time, all else equal|
|**Employer size (ln employees)** |**1.10** |Larger workplaces convert to organizing 10% faster per unit of log-scale size |
|Retaliation |0.54 |46% reduction (Selection Effect — retaliation cases concentrated at already-unionized workplaces) |
|Bargaining (8(a)(5)) |0.78 |22% reduction (also concentrated at existing-union sites) |

**Robustness check on discrimination effect.** We verified the discrimination effect across five model specifications: univariate (HR=1.79), with employer size control (HR=1.78), raw event rates (1.94% with a discrimination allegation vs 1.08% without), period-stratified, and with allegation count added. All specifications produce a strong, significant accelerating effect. Most striking, the discrimination effect intensifies dramatically over time: HR = 1.43 (Pro-Labor Expansion) → 1.75 (Employer-Favorable) → 2.07 (Labor Restoration) → **3.45 (Cemex Era)**, each fitted on that period's employers with the same case-level covariates. The Cemex Era ratio is about 2.4× the Pro-Labor Expansion ratio; the Cemex Era has the shortest follow-up, so its estimate is the least precise.

A single high-profile termination perceived as discriminatory is the strongest catalyst for formal organizing — and that sensitivity increased substantially under the post-2023 regulatory environment.

### Finding 5: About One in Six RC Petitions Followed a Recent CA Charge

Among RC petitions filed from 2016 onward (so that every petition has a full three-year lookback), **17.7%** were filed at an employer that had a CA charge in the prior three years; counted by employer, the share is **11.2%**. For those petitions, the median time from the most recent prior CA filing to the RC petition was **159 days (about 5 months)**. Separately, among employers whose first CA charge was later followed by an RC petition within three years, the median gap from that first charge was **250 days (about 8 months)**. The months after a ULP charge are the period for proactive compliance review and grievance resolution.

### Finding 6: Southern States Show Differentiated Organizing Patterns

While traditional union strongholds (CA, NY, IL) maintain steady volumes, the South shows a sharp split between two patterns. Several Southern Industrial Belt states with concentrations of foreign manufacturer investment (TN, NC, GA, AL, KY, SC, MS) show substantial Cemex Era growth — Tennessee +111% over the Employer-Favorable-era baseline, Kentucky +65%, Georgia +56%, North Carolina +50%. Alabama (+8%) and South Carolina (+24%) grew much less. Texas (+25%) and Florida (+23%) grew moderately from large bases. This pattern suggests that organizing is expanding into regions where workforce composition has shifted toward larger industrial employers, particularly EV and auto manufacturing.

### Finding 7: Cemex Doctrine as a Natural Experiment — Exploratory Evidence

To explore whether the *Cemex* shift amplified the discrimination effect, we examine the August 25, 2023 *Cemex* decision as a quasi-experimental policy change. We compare matched 12-month windows on either side of the ruling (Aug 2022 – Aug 2023 vs. Aug 2023 – Aug 2024), using employers without discrimination allegations as a comparison group:

|Group |Pre-Cemex 180-day RC rate|Cemex Era 180-day RC rate|Within-group change|
|------------------------------|-------------------------|-------------------------|-------------------|
|No discrimination allegation |0.301% |0.204% |-0.097 pp |
|With discrimination allegation|0.963% |1.489% |**+0.526 pp** |

**Difference-in-Differences estimate: +0.624 percentage points.** State-clustered bootstrap 95% CI: [+0.124, +1.179] pp; p = 0.020 (2,000 draws). The interval excludes zero, but this is still one pre/post comparison with a single 12-month window on each side, and parallel pre-trends are not tested. We therefore read it as *exploratory evidence* consistent with the hypothesis that the Cemex Doctrine amplified the organizing-trigger effect of discrimination cases, not as standalone causal proof.

In relative terms, discrimination allegations roughly tripled the 180-day RC conversion rate before Cemex (0.301% → 0.963%, ~3.2×) and increased it about sevenfold after Cemex (0.204% → 1.489%, ~7.3×). The Cox PH and exploratory DiD analyses point in the same direction via independent specifications, which adds contextual confidence to the pattern.

-----

## Methodology Notes

### Statistical Models Used

|Model |Purpose |Specification |
|---------------------------------|-------------------------------------------------------------------------|---------------------------------------------------------------------------------------|
|**Panel Fixed Effects (OLS)** |Estimate ULP → RC pathway |State fixed effects, clustered standard errors by state, seasonal dummies |
|**Cox Proportional Hazards** |Identify employer-level risk factors for CA → RC transition |Time-to-event framework with right-censoring at 3 years |
|**Kaplan-Meier + Log-Rank** |Compare survival curves across policy regimes |Non-parametric, no distributional assumptions |
|**Hansen Threshold Regression** |Test for non-linear breakpoints in ULP → RC relationship |Grid search over the 10th–90th percentiles of CA(t-1); no bootstrap test of the threshold |
|**Difference-in-Differences** |Exploratory quasi-experimental estimation of Cemex Doctrine interaction |Matched 12-month windows, difference in group means with state-clustered bootstrap (2,000 draws)|
|**Kruskal-Wallis** |Compare distributions across regimes |Non-parametric test for monthly RC filing counts |
|**Chi-Square** |Compare certification rates across regimes |Contingency table analysis |
|**Robustness checks** (`07_robustness.py`) |Test the panel and survival results against alternative specifications |Two-way fixed effects with lagged RC, reverse-direction model, PPML, national interrupted time series with Newey-West errors; Cox confidence intervals, Schoenfeld test, discrimination × period interaction, missing-size indicator, 2013 burn-in, DiD cell counts |

### Policy Regime Boundary Dates

This analysis defines regime transitions at presidential inauguration dates (January 20). In practice, NLRB policy shifts do not occur instantaneously at inauguration. Board members serve staggered five-year terms; Senate confirmation of new appointees typically requires 6–9 months; and landmark case decisions — which operationalize the new Board majority’s policy direction — may follow 12–18 months after the new president takes office. This means the true “treatment onset” for each regime lags the inauguration date by a variable and imprecise interval.

We retain inauguration dates as boundaries for three reasons: (1) they are unambiguous, publicly verifiable, and replicable — any alternative date (e.g., the date a new Board majority was seated) would require case-by-case historical research and introduce subjective judgment; (2) the regime labels describe the *political environment* in which NLRB cases are filed, not the Board composition at the moment of filing — filers respond to the perceived direction of policy, which shifts with the election outcome itself; and (3) any measurement error introduced by the lag is symmetric across regimes and attenuates estimated regime effects toward zero, meaning our findings are conservative lower bounds of the true policy impact.


### Questions This Analysis Does Not Answer

**1. How would findings change with full industry-level segmentation?**

NLRB cases do not include NAICS industry codes. The current analysis aggregates across all industries within each state-quarter. Industry-specific organizing dynamics — particularly the divergent patterns we suspect between manufacturing, healthcare, food service, and retail — remain unmeasured. The follow-on project will use NLP-based classification on the `Case Name` field to assign NAICS codes, enabling industry-specific risk scoring and sector-level analysis.

**2. What would a richer text-based analysis of unfair labor practice complaints reveal?**

The NLRB Allegations field contains only 55 unique standardized phrases, which made regex-based feature extraction reliable but also constrained the depth of analysis. Full-text complaint documents (PDFs) contain narrative detail about specific management actions, supervisor identity, worker descriptions, and facility characteristics that cannot be extracted from the structured Allegations field. A document-level NLP pipeline using domain-adapted language models (Legal-BERT or fine-tuned alternatives) could extract entity-relationship information that becomes new covariates in the Cox model.

**3. How robust is the Cemex effect over a longer observation window?**

The Cemex Era regime currently spans only 25 months (August 2023 – September 2025), the shortest of the four regimes by a wide margin. Several findings — the dramatic intensification of the discrimination hazard ratio (HR=3.45), the lowered organizing threshold (γ=81), and the +0.62pp DiD estimate — could reflect novelty effects that attenuate as practitioners on both sides adapt to the new doctrine. Distinguishing permanent structural shifts from transitional dynamics will require an additional 24 months of observation.

**4. Are the patterns we identify driven by direct causation, by employer-level marker effects, or by both?**

All findings are derived from observational NLRB records, not from a randomized experimental design. The discrimination → organizing finding, in particular, may reflect a direct catalyst effect (a discrimination event galvanizes coworker mobilization) or may reflect a marker effect (discrimination is a visible symptom of broader hostile management culture, and the underlying culture is what drives organizing). The exploratory Cemex DiD analysis (Finding 7) provides an additional quasi-experimental lens within this dataset, and both interpretations support the same compliance recommendation. Still, the underlying mechanism cannot be fully resolved without firm-level survey data on management practices and employee sentiment.

**5. What would a properly identified study of labor market pressure look like?**

We initially merged Census Bureau Quarterly Workforce Indicators (QWI) to test whether wage stagnation and falling turnover predict organizing. We removed those analyses from the final report after concluding that uncontrolled state-level inflation differentials (state CPI variation up to 21%) and the inability to separate voluntary from involuntary turnover (QWI does not provide this split) compromised the validity of the wage and turnover coefficients. A future study using BLS Regional CPI for proper real-wage construction and BLS JOLTS data for voluntary quit rates separated from layoffs would test the Hirschman Exit-Voice mechanism more rigorously than was possible here.

-----
## Figures

All figures are generated by `04_visualizations.py`.

**COVID-19 annotation.** Chart A1 carries a dedicated COVID-19 overlay (described in detail in its section). This annotation was added because the pandemic’s acute disruption period (March–September 2020) falls entirely within the Employer-Favorable administrative regime. Without a visual marker, a reader could incorrectly attribute the 2020 RC petition trough — the lowest monthly total in the entire 12.75-year dataset — to NLRB policy effects rather than to the pandemic-driven shutdown of normal business and legal activity. No other chart carries this annotation; A2 through D3 aggregate data to the regime, employer, or DiD-cohort level, where the monthly shock is absorbed and does not require separate notation.

-----

### F1. Executive Summary — Key Metrics

<img width="2696" height="1530" alt="f1_kpi_summary" src="f1_kpi_summary.png" />

**The 6 metrics and why each was chosen.**

- **250 days** — The median time from an employer’s first CA charge to a first RC petition at the same employer, among employers where the transition occurred within three years. This is the operational planning horizon: an ER team that receives a CA charge and does not address its root cause has roughly eight months before that unresolved grievance is likely to escalate into a formal organizing attempt.
- **55.4%** — The union certification rate for closed RC petitions filed under the Cemex Era regime (August 2023–September 2025), the highest of the four regimes, though only 0.4 points above Labor Restoration (55.0%). For comparison, the Employer-Favorable-era rate was 51.4%.
- **1.69×** — The hazard ratio for discrimination (Section 8(a)(3)) allegations from the Cox proportional hazards model. An employer charged with discriminatory discharge or discipline faces a 69% higher hazard (instantaneous rate) of a first union petition than an otherwise similar employer without that allegation. This is the single strongest case-level predictor in the model.
- **+56.8%** — The year-over-year increase in RC petitions from 2021 (1,374) to 2022 (2,154). This was the largest single-year jump in the study period and marks the turning point in the post-COVID organizing wave.
- **11.2%** — The share of employers with an RC petition filed from 2016 onward that had a CA charge in the three years before that petition (17.7% when counted per petition). Most petitioned employers had no recent CA charge on record, so a charge history is a useful signal but not a prerequisite.
- **3.45×** — The discrimination hazard ratio when the Cox model is fitted on Cemex Era employers alone, up from 1.43× in the Pro-Labor Expansion period. The Cemex Era has the shortest follow-up, so this estimate is the least precise of the four.

**What practitioners should see.** These six numbers constitute a minimum viable compliance-monitoring briefing. Any labor relations team that tracks its facilities against these benchmarks — charge recency, charge type, regional certification rates, and state-level ULP volume — has the inputs needed to identify unresolved workplace grievances early.

-----

### A1. Monthly NLRB Filings, 2013–2025

<img width="2557" height="1110" alt="a1_monthly_timeseries" src="a1_monthly_timeseries.png" />


**What this chart shows.** A dual-axis time series covering every month from January 2013 through September 2025. The left vertical axis and the dark ink line track monthly CA filings — charges alleging employer unfair labor practices under Section 8(a) of the NLRA. The right vertical axis and the **GT Focus Gold** line track monthly RC petition filings — formal worker requests to hold a union representation election. Four alternating parchment and off-white background bands mark the four presidential policy regimes, allowing the viewer to simultaneously read absolute filing volumes and the policy context in which they occurred.

**COVID-19 annotation.** A warm-tinted band covers March 11 through September 30, 2020. March 11, 2020 is the date the World Health Organization declared COVID-19 a global pandemic. The band ends September 30, 2020, when broad economic reopening was underway across most U.S. states. A dashed red vertical line marks the exact declaration date, and a small labeled pill annotation identifies the period. The annotation is present because the 2020 RC trough — the lowest month in the study period (April 2020, 51 petitions) and the lowest quarter (2020 Q2, 248 petitions) — falls within the Employer-Favorable administrative regime band. Without this marker, a reader scanning the chart could attribute that trough to NLRB policy suppression rather than to the pandemic shutdown. The annotation makes explicit that the 2020 dip is an external shock, not a policy outcome, which is essential for correctly interpreting the Employer-Favorable-era monthly average (131 petitions) cited in chart A2.

**What the chart reveals.**

- A visible decline in RC petition volumes from 2017 through mid-2020, consistent with a combination of Employer-Favorable-era NLRB enforcement posture and the pandemic-induced disruption.
- A V-shaped recovery beginning in late 2020 that accelerates sharply through 2021 and peaks in early 2022 — the Starbucks and Amazon organizing wave — with the highest monthly RC count in the dataset (March 2022, 237 petitions).
- Sustained elevated activity from August 2023 onward under the Cemex Era regime: 21 of the 25 full months from September 2023 to September 2025 were above 170 RC petitions, with a low of 125.
- A repeating seasonal pattern: summed over all years, RC petitions are highest in March and April and lowest in December, and CA charges are highest in August and lowest in December. Any forecasting model built on this data must include seasonal controls.

**What practitioners should see.** The GT Focus Gold line is the leading indicator to watch. When RC petitions in a region have been climbing for two or more consecutive months, ULP charges tend to follow within one to two quarters — or have already been filed. This chart provides the macro backdrop against which any facility-level alert should be contextualized.

-----

### RC Petition Volume & Union Win Rate by Policy Regime
<img width="2021" height="1180" alt="a2_period_bars" src="a2_period_bars.png" />

**What this chart shows.** A paired visualization comparing the four administrative periods on two dimensions simultaneously. The vertical bars (left axis) show the monthly average number of RC petitions filed during each regime. All four bars share a uniform muted gray color so the visual focus rests on bar height, not on the regime color coding. The GT Focus Gold line with circular markers (right axis) shows the union certification rate — the percentage of closed RC cases in which the union won the election and received NLRB certification — for each regime. Percentage labels are positioned directly below each marker so they do not overlap the bar labels.

**What the chart reveals.**

The certification rate rises in every regime, from 47.5% (Pro-Labor Expansion) to 51.4% (Employer-Favorable), 55.0% (Labor Restoration) and 55.4% (Cemex Era). Petition volume does not follow the same path: it falls from 169 per month (Pro-Labor Expansion) to 131 (Employer-Favorable), then rises to 153 (Labor Restoration) and 180 (Cemex Era). The Cemex Era therefore combines the highest petition volume with the highest win rate, so it likely produces more union wins per month than any earlier regime.

The Employer-Favorable bar incorporates the COVID-19 pandemic trough (see A1). Without COVID, the Employer-Favorable-era figure would be moderately higher, though still the lowest of any full-year administrative period in the dataset.

**What practitioners should see.** The rightmost bar and the rightmost marker on the certification line define the post-2023 operating environment. Any compliance benchmark or labor-relations framework calibrated on Employer-Favorable-era parameters underestimates both the volume and the certification rate of recent representation activity. The regime shift from Employer-Favorable to Cemex Era represents a 38% increase in petition volume and a 4 percentage-point increase in union certification rate.

-----

### Annual RC Petitions by State — Top 20 States

<img width="1699" height="1840" alt="b1_state_heatmap" src="b1_state_heatmap.png" />

**What this chart shows.** A heatmap in which the 20 states with the highest total RC petition volume across the full study period are listed on the vertical axis, and the four administrative regimes appear as columns on the horizontal axis. Each cell displays the annualized petition count for that state-regime combination — calculated from the state-quarter panel by dividing the total petitions filed during the regime by the number of years in that regime (Pro-Labor Expansion: 4.05 years; Employer-Favorable: 4.0 years; Labor Restoration: 2.59 years; Cemex Era: 2.10 years). Annualizing removes the distortion caused by regimes of unequal length. Color intensity scales from pale blue (low annual volume) to deep GT Navy (high annual volume), using a custom two-tone gradient anchored to GT Navy.

**What the chart reveals.**

California, New York, Illinois, and Pennsylvania occupy the top four rows across all regimes — these are states with large workforces, established union infrastructure, and long histories of labor organizing. They are consistently high-volume regardless of who controls the NLRB, though their paths differ: Illinois rose 49% from the Employer-Favorable era to the Cemex Era and California 24%, while New York was flat.

The analytically important signal is in the middle of the chart. Oregon (+248%, from about 30 to 105 petitions per year), Washington (+84%), Minnesota (+81%), Ohio (+73%) and Indiana (+60%) show the largest increases in the Cemex Era column relative to their Employer-Favorable-era baseline. New Jersey moved the other way (-16%). This pattern indicates geographic expansion: the post-2021 organizing wave is not simply a recovery of activity in traditional union strongholds but a broadening of organizing into states that historically had lower union density. This is consistent with the Starbucks campaign strategy of targeting non-traditional markets and with the Cemex Doctrine changing election dynamics across jurisdictions.

**What practitioners should see.** Compare the color intensity of a state’s row from left (Employer-Favorable) to right (Cemex Era). If the rightmost cell is noticeably darker, that state is on an accelerating trajectory. Multi-state employers should rank their facility states by this gradient — the states with the largest left-to-right darkening are the regions where proactive investment in employee-relations and compliance infrastructure is most warranted.

-----

### Southern States — Annualized RC Petitions
<img width="1659" height="1686" alt="b2_southern_heatmap" src="b2_southern_heatmap.png" />

**What this chart shows.** A focused heatmap covering 14 Southern U.S. states (the Census Bureau South Region without Delaware, Maryland and DC: AL, AR, FL, GA, KY, LA, MS, NC, OK, SC, TN, TX, VA, WV) with the same four-period column structure and the same GT Navy intensity scale used in B1. Southern Industrial Belt states with concentrated foreign manufacturer investment (KY, TN, GA, AL, SC, NC, MS — automotive and EV plants: Hyundai, Toyota, Volkswagen, BMW, Mercedes, Volvo, Rivian) are indicated in the text below the chart. States are sorted by total petition volume across all four periods.

**What the chart reveals.**

The South does not move as a single block. Three distinct patterns emerge:

- **Industrial Belt acceleration.** Tennessee shows the most striking growth — annualized RC petitions climbed from 9.5 (Employer-Favorable) to 20.0 (Cemex Era), a 111% increase. Kentucky (+65%), Georgia (+56%), and North Carolina (+50%) follow the same trajectory. Louisiana also rose sharply (+227%), but from a small base (19 to 33 petitions in total). This pattern coincides with the Volkswagen Chattanooga UAW certification (April 2024), the establishment of Hyundai Metaplant Georgia, and the growth of the EV manufacturing corridor across the Carolinas and Georgia. The Cemex Doctrine appears to be materially affecting organizing activity in regions with concentrated industrial employment.
- **Stable high-volume states.** Texas and Florida remain the highest-volume Southern states by absolute count, but their growth rates are moderate (TX +25%, FL +23%) — large workforce bases generate steady filing volumes regardless of regime.
- **Persistent low-activity states.** Mississippi and Arkansas stay at about 3 to 7 petitions per year, and South Carolina and Oklahoma at about 5 to 9, throughout the study period. Smaller workforces and the historic absence of large-scale industrial concentration limit the organizing pipeline.

**What practitioners should see.** For employers operating in the Southern Industrial Belt, the data signals a structurally different labor-relations environment than the broader Southern norm. Right-to-work statutes in these states constrain post-certification union security but do not affect federal election rules or NLRB remedies. Facilities in TN, NC, KY, and GA — particularly those in the EV and foreign-automotive supply chain — should benchmark their compliance readiness against higher-activity regions rather than historical Southern baselines.

-----
### ULP Allegation Prevalence by Policy Regime

<img width="2349" height="1034" alt="c1_theme_heatmap" src="c1_theme_heatmap.png" />


**What this chart shows.** A heatmap with nine allegation themes on the vertical axis and the four policy regimes on the horizontal axis. Each cell shows the percentage of CA cases filed in that regime that contained the given allegation type. Allegation types were extracted from the NLRB Allegations field using structured regex patterns against 55 unique NLRB-coded phrases. Color intensity scales from white (low prevalence) to deep GT Navy (high prevalence). The chart is read row-by-row: a row that darkens consistently from left to right indicates a theme that is growing across regimes.

**What the chart reveals.**

The “Coercive Rules” row is the most dramatic. It darkens from 6.1% under Employer-Favorable to 11.5% under Cemex Era — an increase of about 88%. The timing matches the NLRB’s August 2023 *Stericycle* decision, which replaced the prior permissive standard for evaluating employer workplace rules with a stricter “reasonably construe” test. Under *Stericycle*, any handbook policy that workers could reasonably interpret as restricting their right to engage in concerted activity is presumptively unlawful, regardless of employer intent, unless the employer shows that the rule advances a legitimate and substantial business interest that a narrower rule could not serve. The rise in Coercive Rules charges is consistent with workers and unions invoking this new standard within months of the decision; the data alone do not show that the decision caused it.

“Retaliation” (discharge or discipline for concerted activity under Section 8(a)(1)) stays near 38–40% for the first three regimes and rises to 44.5% in the Cemex Era. “Bargaining Refusal” (Section 8(a)(5)) remains the highest-volume allegation type at 47–52%, but it is structurally different from the others: 8(a)(5) charges arise primarily at already-unionized workplaces where an employer refuses to negotiate in good faith, not at organizing targets. The “Discrimination” row (Section 8(a)(3)) falls from 34.9% to 27–28% in the two most recent regimes, but it is the most consequential for escalation risk — see chart D2.

**What practitioners should see.** The “Coercive Rules” column under Cemex Era is the most directly actionable compliance finding in the entire dataset. Labor relations teams should audit employee handbooks, attendance policies, social media policies, solicitation and distribution rules, and confidentiality policies governing wages or working conditions against the *Stericycle* standard. These are the charges growing fastest and the ones most directly correctable through proactive policy compliance.

-----

### Time to First Union Petition After Initial ULP Charge

<img width="1946" height="1304" alt="d1_survival_curves" src="d1_survival_curves.png" />


**What this chart shows.** Kaplan-Meier survival curves estimated for 80,705 unique employers, each tracked from the date of their first CA charge through either their first RC petition (the event) or the end of the study period (right-censoring). Survival is defined as the probability that an employer has not yet received an RC petition at a given number of days after the first CA charge. Each of the four administrative periods is plotted as a separate step-function curve with a faint confidence band. The four curves are colored in the regime palette: slate gray (Pro-Labor Expansion), ink black (Employer-Favorable), GT Navy (Labor Restoration), and GT Focus Gold (Cemex Era).

The y-axis spans only 0.975 to 1.000. This narrow range is deliberate. Overall, only 1.3% of employers with a CA charge receive an RC petition within three years — the absolute event rate is low. However, the meaningful differences between regimes occur within this narrow band, and collapsing the axis to its informative range makes those differences readable. A chart spanning 0 to 1.0 would show four nearly identical lines at the very top, rendering the regime differences invisible.

**What the chart reveals.**

The Pro-Labor Expansion curve (slate gray) falls most steeply — employers who received their first CA charge between 2013 and January 2017 had the highest probability of subsequently receiving an RC petition (about 1.9% within three years). The Employer-Favorable (ink black), Labor Restoration (GT Navy) and Cemex Era (GT Focus Gold) curves lie close together: about 1.1% within three years for the first two, and 0.8% for the Cemex Era at the end of its curve, which stops at about 770 days because the data end in September 2025.

Log-rank tests confirm that the Pro-Labor Expansion curve is statistically different from all three later regimes (all p < .001). The three later curves are not statistically different from one another (p = .45 to .92). In other words, the conversion rate from a first CA charge to a petition fell after 2017 and did not recover in the later regimes, even though petition volume did (see A2).

**What practitioners should see.** The vertical gap between curves at any given day count represents the difference in cumulative petition risk by regime. For a company with 500 facilities, even a 0.3 percentage-point difference in per-facility annual petition probability translates into roughly 1–2 additional organizing campaigns per year. The chart quantifies what regime shift means at the portfolio level.

-----

### Risk Factors for CA → RC Transition — Cox Proportional Hazards
<img width="2018" height="1230" alt="d2_forest_plot" src="d2_forest_plot.png" />


**What this chart shows.** A forest plot displaying the hazard ratios, 95% confidence intervals, and statistical significance of the seven case-level allegation and structural factors from the Cox proportional hazards model. Administrative period dummies (Employer-Favorable, Labor Restoration, Cemex Era) were included in the model fit to control for time-varying baseline hazards but are excluded from the visual display because their effects are already shown in chart D1 and would otherwise compete with the case-level factors that are the focus of this chart.

The horizontal axis represents the hazard ratio — the multiplicative change in the instantaneous rate of CA-to-RC transition associated with each predictor. The **GT Focus Gold vertical line at HR = 1.0** marks no effect. Points plotted to the right of the gold line indicate factors that accelerate the transition; points to the left indicate suppression. Horizontal error bars span the 95% confidence interval. **GT Navy markers** denote statistically significant accelerators (p < 0.05, HR > 1); dark gray markers denote statistically significant suppressors (p < 0.05, HR < 1); muted gray markers denote non-significant effects.

**What the chart reveals.**

The single largest accelerator is the “Discrimination” indicator: an employer whose first CA charge includes an allegation of discriminatory discharge or discipline faces a hazard ratio of 1.69, meaning its hazard (instantaneous rate) of the CA-to-RC transition is 69% higher than that of an otherwise similar employer without that allegation. This finding is interpretively robust — a discriminatory termination of an employee visibly active in organizing sends a clear signal to the remaining workforce about management’s willingness to tolerate protected activity, often galvanizing rather than deterring further mobilization. The discrimination effect is larger in the Cemex Era period (HR=3.45 when fitted on the Cemex Era subset alone).

“Number of allegations” (HR = 1.23) and “Log employees” (HR = 1.10) are the next two significant accelerators. Each additional allegation in a single charge increases transition hazard by 23%; multiplying the number of covered employees by about 2.7 (one unit on the natural-log scale) increases hazard by 10%. Both effects are additive: a large employer facing a multi-allegation discrimination charge occupies the highest-risk position in the model.

On the suppressive side, the “Retaliation” indicator (HR = 0.54) appears counterintuitive but is methodologically sound. Retaliation charges under Section 8(a)(1) most frequently arise at workplaces that already have a union — management retaliating against protected concerted activity by existing union members. Such workplaces do not generate new RC petitions (the union is already certified), which mechanically lowers the hazard ratio for this variable.

**What practitioners should see.** This chart provides a case-level compliance triage framework. When an ER team receives a new CA charge, the first questions to ask are: Does it include an 8(a)(3) allegation? How many counts does it contain? What is the size of the covered workforce? Affirmative answers to all three questions place the facility in the highest-risk quadrant. Prioritizing senior ER review and fair-treatment remediation according to this profile — rather than treating all charges equally — is the most operationally efficient application of this model.

-----

### Cemex Doctrine as a Natural Experiment — Exploratory Difference-in-Differences

<img width="2210" height="1460" alt="d3_did_natural_experiment" src="d3_did_natural_experiment.png" />

**What this chart shows.** A parallel-trends visualization implementing an exploratory Difference-in-Differences (DiD) estimation. The August 25, 2023 *Cemex Construction* decision is treated as an exogenous policy shift — employers and unions did not choose its timing, and its effect on enforcement standards was immediate. We compare two matched 12-month cohorts of employers who received their first CA charge: the **Pre-Cemex cohort** (Aug 2022 – Aug 2023, n = 6,316) and the **Cemex Era cohort** (Aug 2023 – Aug 2024, n = 7,340). The outcome is the probability that an RC petition follows the CA charge within 180 days.

The horizontal axis shows the two time periods, separated by a dotted GT Focus Gold vertical line marking the Cemex Doctrine effective date. Two trend lines are plotted: the dark gray line tracks the RC conversion rate for employers without discrimination allegations (comparison group, used to identify general policy-environment shifts), and the GT Navy line tracks employers with discrimination allegations (treatment group). The dashed line shows the counterfactual: what the discrimination cohort’s Cemex Era rate would have been if it had moved in parallel with the no-discrimination comparison group. The vertical Dark Gold arrow at the right of the chart isolates the DiD difference — the gap between the actual Cemex Era rate for the discrimination group and the counterfactual.

**What the chart reveals.**

In the Pre-Cemex year, employers without discrimination allegations had a 0.301% RC conversion rate within 180 days; those with discrimination allegations had 0.963%. After Cemex, the no-discrimination rate dropped slightly to 0.204% (consistent with broad enforcement-environment factors not specific to discrimination), while the discrimination group rose sharply to 1.489%. The DiD estimate isolates the change associated with Cemex’s interaction with discrimination cases:

**+0.624 percentage points (state-clustered bootstrap 95% CI: [+0.124, +1.179] pp; p = 0.020).**

The estimate is significant at the 5% level, but it rests on a single 12-month window on each side of the decision and parallel pre-trends are not tested, so we do not read it as causal proof. The result is best interpreted as *exploratory evidence* consistent with the Cemex Doctrine amplifying the organizing-trigger effect of discrimination cases beyond general secular trends. The DiD pattern aligns directionally with the Cox PH finding (HR = 3.45 for discrimination in the Cemex Era period alone).

**What practitioners should see.** The combined evidence reinforces the central compliance message: fair, consistent disciplinary practices and proactive discrimination prevention are high-impact labor-relations investments, and the escalation stakes surrounding 8(a)(3) charges rose measurably after August 2023.

-----
## How to Use This Data

**For ER/LR practitioners:** Start with `state_quarter_panel.csv`. Filter to your state(s) of interest. Track `ca_count` and `n_coercive_rules` quarter-over-quarter. Combined with chart B2 (Southern Industrial Belt), this lets you benchmark your facility’s region against documented labor-relations trajectories.

**For researchers:** The `combined_panel.csv` file supports case-level analysis. The `Allegations` field can be parsed with simple regex (55 structured phrases) to create binary features for any classification or prediction model.

**For executives:** The key numbers to brief leadership on are these: **250-day median** (~8 months) from first complaint to petition; **55.4% certification rate** in the post-2023 regulatory environment; **69% higher petition hazard** after a discrimination charge (3.45× in the Cemex Era regime, with exploratory DiD evidence pointing the same way at p = 0.020). These are the inputs to any proactive labor-relations compliance model.
