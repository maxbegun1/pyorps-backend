# Additional feature review — 2026-11-21

Decision: no additional input was added to the deployed scenario models. The review supports investigating some fields, but does not establish point-in-time provenance and stable improvement sufficient for deployment. The existing models still use queue age, project capacity and technology, with their previously documented limitations.

## Data integrity

The MISO panel contains 5,276 projects and the NYISO panel 1,732. Among projects with multiple quarterly rows, capacity, technology, service, state, county, utility and cluster have exactly one nonmissing value per project in both panels. This pattern alone does not prove leakage, but it shows the panels do not document when changes to those fields were known. The research source describes static inputs as end-of-period snapshots. MISO's outcome preparation excludes records using later recorded outcome/status and may create selection bias; NYISO has withdrawal-date proxies and its event is IA or operation.

MISO service is populated for 67.1% of projects: 3,321 NRIS, 209 ERIS and 12 mixed. NYISO service is unpopulated. MISO state, county and POI are highly populated, but unknown values and potential revisions remain. NYISO utility and county are highly populated, but field values can be later snapshots. Capacity and technology used by the existing models have the same timing caveat. Storage type can be represented in technology; separate storage MW and duration were not validated here.

The available MISO phase/cohort snapshot is dated November 2, 2026; the LBNL 2023/2024 extracts have conservatively documented availability November 11, 2026. These are not verified quarterly history for older model origin dates. Reconstructed MW ahead changes over quarterly rows but depends on project MW and queue membership histories that need provenance and outcome-date checks. It is not a measure of electrical congestion. The future backlog is frozen in the feature test rather than forecast.

## Incremental tests

`econometrics_feature_probe.py` compares additions one at a time with the existing three-input model architecture. It trains on quarterly rows strictly before January 2020, 2022 and 2023, and evaluates 1-, 2- and 3-year cumulative competing-risk outcomes when the follow-up window is available. The NYISO event combines IA and operation. Each comparison uses the same records for all models at a given origin and horizon. Brier and log loss are multiclass; lower is better. The 2022 and 2023 origins have already been examined in prior work and are not an untouched independent test. The method excludes individually censored cases rather than adjusting for censoring and can be biased; each origin can include repeated projects. Outputs are in `econometrics_feature_results.json`, including predicted/observed rates, AUC and solar/wind groups. A separate rerun reproduced all 264 rows exactly in the same environment; this is a reproducibility check, not independent external validation.

For the 2022/2023 origins and available 1–3-year horizons, equal-weight mean multiclass Brier was 0.4632 for the MISO three-input baseline. Adding service gave 0.4697, state 0.4914, utility 0.4835, MW ahead 0.6119 and entry year 0.4840. Thus none improved the average in this retrospective comparison. For NYISO the corresponding baseline was 0.5461; utility gave 0.5406, county 0.5436, MW ahead 0.5253 and entry year 0.5563. The apparent NYISO improvement cannot be treated as release evidence: fields may be revised later and calibration remained poor. For example, at the 2022 origin and three years, the NYISO model with MW ahead predicted 41.5% withdrawal versus 73.7% observed. At the 2023 origin and two years, it predicted 25.5% versus 81.1% observed. These rates are complete-case, not censoring-adjusted population estimates.

## Field decisions

- State / county / utility: keep out for now. Check historical publication dates and independent time-held-out subgroup calibration before adoption.
- MISO ERIS / NRIS: keep out; missingness and small ERIS sample limit support, and later tests did not improve. NYISO service is missing.
- MW ahead: investigate further for NYISO, but do not adopt until point-in-time project capacities and queue membership can be verified and a future-queue assumption is specified. The MISO test worsened.
- Study phase / cluster: do not backfill later snapshots into historical quarters. Need dated source vintages and adequate subsequent follow-up.
- Storage capacity and duration: no validated historical inputs were demonstrated. Technology category alone distinguishes some hybrids.
- Entry year: known for submitted projects, but the tested addition did not consistently improve later results; it can also encode policy shifts and must not be interpreted causally.

These tests do not prove the current deployed features are accurate: their provenance and subgroup calibration also remain unresolved. A defensible next evaluation requires archived snapshots with known availability, robust handling of censoring and incomplete outcomes, and genuinely future data not used for tuning.
