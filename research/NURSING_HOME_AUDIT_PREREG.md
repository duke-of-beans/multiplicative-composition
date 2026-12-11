# Nursing-home star ratings: pre-registered audit rule

**Written:** 2026-12-10, before any outcome or ownership data was examined.
**Order:** wo-20261211-dbdeb9cb (money-steering fields; third field).

## Why this field
Medicare's Care Compare overall star rating starts from the health-inspection rating (independent:
state inspectors) and is moved up or down by the staffing rating and the quality-measure (QM) rating.
QM is largely built from facility-reported resident assessments. If a weak inspection record can be
lifted by components the operator controls, the overall star is a place where a zero can be hidden,
and families choosing a home see the overall star first.

## Rule (fixed before looking)
- Data: CMS Provider Data Catalog, Nursing Homes "Provider Information" (4pq5-n9py), release of 2026-11-01.
- Parts: Health Inspection Rating, Staffing Rating, QM Rating (1-5 stars).
- **Hidden zero:** Overall Rating >= 4 while Health Inspection Rating = 1. Secondary: Overall >= 3 with Health Inspection = 1.
- Audit tool question 1 run on the three parts, with 1 star as the "zero" threshold.
- Exposure check (descriptive, not validation, because inspections feed both): at the same overall star,
  compare fines (Penalties, g6vv-u9sr), abuse icon and Special Focus status between hidden-zero homes and the rest.
- Ownership: report hidden-zero rates by ownership type and by chain (chains with >= 20 rated facilities).
  This describes where the pattern sits. It does not show intent.
- Forward validation (later, needs archived releases): rating at t, later fines, abuse citations,
  ownership changes and COVID-19 deaths after t.
