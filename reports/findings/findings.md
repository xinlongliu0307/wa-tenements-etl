# Findings from the DMIRS-003 load

## 1. Corridor hypothesis

Comparable tenements: 20,411; mismatched > 10%: 390. Unsurveyed tenements analysed: 13,375.

**Mismatch rate by equivalent width (unsurveyed)**

| width_bin | group | n | mismatched | pct |
|---|---|---|---|---|
| <50 | Miscellaneous licence | 1433 | 191 | 13.3 |
| <50 | Other types | 89 | 5 | 5.6 |
| 50-100 | Miscellaneous licence | 850 | 37 | 4.4 |
| 50-100 | Other types | 221 | 10 | 4.5 |
| 100-200 | Miscellaneous licence | 722 | 14 | 1.9 |
| 100-200 | Other types | 1726 | 27 | 1.6 |
| 200-500 | Miscellaneous licence | 699 | 11 | 1.6 |
| 200-500 | Other types | 2243 | 49 | 2.2 |
| 500-1k | Miscellaneous licence | 472 | 2 | 0.4 |
| 500-1k | Other types | 3742 | 27 | 0.7 |
| 1k-2k | Miscellaneous licence | 346 | 0 | 0.0 |
| 1k-2k | Other types | 370 | 5 | 1.4 |
| >2k | Miscellaneous licence | 311 | 3 | 1.0 |
| >2k | Other types | 151 | 4 | 2.6 |

**Shape and size of differences (unsurveyed)**

| group | mismatched | n | median_width_m | median_compactness | median_abs_diff_ha | pct_calc_larger |
|---|---|---|---|---|---|---|
| Miscellaneous licence | False | 4575 | 124.01 | 0.17 | 0.08 | 48.31 |
| Miscellaneous licence | True | 258 | 28.35 | 0.08 | 0.91 | 26.74 |
| Other types | False | 8415 | 501.40 | 0.64 | 0.06 | 55.46 |
| Other types | True | 127 | 341.35 | 0.44 | 20.82 | 31.50 |

**Width-standardised test.** Observed mismatches in miscellaneous licences: 258. Expected if they mismatched at the other types' rate for the same width: 161.9. Observed/expected ratio: 1.59 (about 1 means width explains the excess; well above 1 means something type-specific remains).

## 2. Datum check (GDA94 vs GDA2020 products)

Matched tenements: 30,608. Reference transformation: GDA94 to GDA2020 (1) (with axis order normalized for visualization).

| group | n | median_shift_m | median_azimuth_deg | median_resid_cm | p95_resid_cm |
|---|---|---|---|---|---|
| Mainland | 30596 | 1.80 | 33.13 | 3.17 | 15.86 |
| Offshore (lon < 110) | 12 | 1.76 | 37.05 | 0.00 | 0.06 |

**Tenements extending east of 129°E in GDA2020**

| class | n | median_east_m_94 | median_east_m_20 | max_east_m_20 |
|---|---|---|---|---|
| Already east of 129E in GDA94 | 3 | 133.5 | 134.4 | 134.8 |
| On or inside 129E in GDA94 | 32 | 0.0 | 0.9 | 1.0 |

**Already east of 129°E in the GDA94 source**

| tid | lat_20 | east_of_129_m_94 | east_of_129_m_20 |
|---|---|---|---|
| E 8001737 | -19.94 | 133.79 | 134.79 |
| E 6900535 | -26.05 | 133.47 | 134.40 |
| L 8000120 | -18.97 | 51.23 | 52.13 |

## 3. Legal-area recording test (miscellaneous licences)

**T1/T3. Count of tenements at exact legal-area values**

| legal_area_ha | misc_licences | other_types |
|---|---|---|
| 0.05 | 1 | 0 |
| 0.08 | 1 | 0 |
| 0.09 | 8 | 0 |
| 0.10 | 8 | 0 |
| 0.11 | 2 | 1 |
| 0.12 | 0 | 0 |
| 0.15 | 0 | 1 |
| 0.20 | 1 | 0 |
| 0.50 | 8 | 2 |
| 0.80 | 2 | 1 |
| 0.90 | 3 | 0 |
| 1.00 | 93 | 4 |
| 1.10 | 3 | 3 |
| 1.20 | 5 | 0 |
| 1.50 | 4 | 0 |
| 2.00 | 33 | 5 |

**T2. Mapped area of miscellaneous licences recorded at heaped values**

| legal_area_ha | n | pct_mapped_smaller | pct_mapped_within_10pct | median_mapped_ha | p10_mapped_ha | p90_mapped_ha | n_mismatched |
|---|---|---|---|---|---|---|---|
| 0.10 | 8 | 87.50 | 25.00 | 0.01 | 0.01 | 0.12 | 6 |
| 1.00 | 93 | 69.89 | 65.59 | 1.00 | 0.32 | 1.00 | 32 |

**T4. Width-standardised ratio with and without heaped legal values (unsurveyed)**

| dataset | observed | expected | ratio |
|---|---|---|---|
| All | 258 | 161.90 | 1.59 |
| Excluding legal area in [0.1, 1.0] ha | 220 | 127.00 | 1.73 |

Miscellaneous-licence mismatches at a heaped legal value: 38 of 258.

