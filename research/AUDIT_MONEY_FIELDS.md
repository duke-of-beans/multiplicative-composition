# Additive audit in fields that steer money

**Created:** 2026-12-10
**Order:** wo-20261211-dbdeb9cb
**Scripts:** `data/tests/hvbp_audit.py`, `data/tests/cpia_audit.py`, tool `tools/additive_audit/`
**Results:** `data/results/hvbp_audit_results.json`, `data/results/cpia_audit_results.json`

## Summary

| | Medicare HVBP | World Bank CPIA |
|---|---|---|
| What it decides | how the 2% Medicare payment withhold is paid back to hospitals | IDA grant and credit allocation (the rating feeds the formula) |
| How it combines | Total Performance Score = mean of 4 domain scores (verified exactly) | mean of 16 criteria (r = 0.996 with the published IRAI) |
| Can it hide zeros? | **yes**: order flips for 17% of pairs | **barely**: order flips for 1% of pairs |
| Hidden zeros | **382 of the 1,154 top-half hospitals (33%) scored 0 in a domain**; 132 in the top quartile | 16 country-years with average >= 3.5 and a criterion <= 2 |
| Who moves | 251 hospitals drop from the top half to the bottom half when multiplied | 15 |
| Independent outcome check | readmissions (HRRP): weakest domain adds nothing beyond TPS (p = 0.56) | growth, child mortality: nothing; conflict: significant but **opposite** to MC |

## Medicare Hospital Value-Based Purchasing (FY2026)

2,299 hospitals with all four domain scores. TPS is exactly the average of the four unweighted domain scores.

- **1,203 hospitals (52%) have at least one domain at 0.** Among the 1,154 in the top half of TPS, **382 (33%)** do. Of these, 265 scored 0 on efficiency and cost, 109 on clinical outcomes (mortality and complications), 7 on safety and 1 on patient experience.
- Example: Three Rivers Medical Center (KY), TPS 65.0, near the top of the program, with clinical outcomes 0, patient experience 90, safety 100, efficiency 70.
- Scored multiplicatively, 251 hospitals move from the top half to the bottom half.

**What a 0 means here (important):** HVBP awards points for beating the national median (achievement) or improving on the hospital's own baseline (improvement). A domain score of 0 means the hospital earned no points in that domain: at or below the national threshold on every measure, with no improvement. It does not mean zero quality. It is a floor in a points system, not an absence.

**Independent check:** readmission performance (HRRP excess readmission ratios; readmissions are not part of any HVBP domain). With TPS known, the weakest domain does not predict readmissions (coefficient -0.0008, p = 0.56). Top-half hospitals with a zero domain average an excess ratio of 1.004, against 0.994 for top-half hospitals with no domain below 10. That gap is small and confounded by their lower TPS (36 against 40). **So far there is no evidence that the hidden zeros matter for patients.** It is a cross-sectional check from one release, not a forward test.

## World Bank CPIA (2005-2024)

2,270 country-years, 127 countries. The 16 criteria move together: the average and the geometric mean correlate 0.999, and the order flips for only 1.2% of pairs. Only 16 country-years have an average of 3.5 or more with a criterion at 2 or below; 10 of them on transparency and corruption.

Forward validation (5 years ahead, year fixed effects, clustered by country): holding the average fixed, the weakest criterion does not predict GDP growth or child mortality. For any battle deaths in the next five years, both the weakest criterion and the gap are significant, but in the direction **opposite** to MC: more lopsided profiles had fewer conflicts.

**Reading:** CPIA scores are assigned by staff using linked rubrics, so the criteria rarely diverge. This is not a field where the audit has anything to find. The conflict result needs its own look before anyone cites it either way.

## What this means for the program

1. **Hidden zeros exist where the parts come from different data sources and can genuinely bottom out.** HVBP qualifies (claims data, surveys, infection reports, spending). CPIA does not (one team, linked rubrics). V-Dem qualified because "elected officials" can be structurally zero.
2. **Showing that hidden zeros exist is not enough.** The claim that will be recognized is that they hurt people or money. HVBP shows the first half (a third of earners have a domain with no points) but not yet the second (no readmission signal).
3. **Next for HVBP:** a forward test using archived releases. Do zero-domain hospitals that were paid as good performers have worse outcomes in the following years than same-TPS peers? Plus, the dollars: Medicare's published payment adjustment factors, to state how much of the withhold went to hospitals with a zero domain.
4. **The tool stops itself.** Question 1 told us CPIA has little room before any modelling. That is the behaviour an index owner needs before trusting it.
