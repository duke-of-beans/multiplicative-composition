# HIRM on high-density EEG under propofol: pre-registered plan

**Written:** 2026-12-10, before the data were downloaded (the repository was returning 503).
**Order:** wo-20261211-998b565e.

## Why
Two scalp channels showed awareness as one-dimensional (signal complexity) and could not measure integration
(`research/HIRM_DIMENSIONS_FULL.md`). This test uses 91-channel EEG, where integration across regions and
differentiation across the scalp can be measured as different things from local complexity.

## Data
Chennu et al. (2016), Cambridge propofol sedation resting-state EEG, CC BY 2.0 UK, doi:10.17863/CAM.68959:
20 healthy volunteers, 91 channels, about 7 minutes in each of baseline, mild sedation, moderate sedation, recovery;
10-s epochs already cleaned; behavioural responsiveness (correct responses out of 40, reaction time) and
plasma propofol per recording.

## Measures per 10-s epoch (fixed now)
- **Complexity (local):** HIRM's Lempel-Ziv measure (exact fast version) and permutation entropy, averaged over channels.
- **Integration (between regions):** weighted symbolic mutual information (King et al. 2013), averaged over channel
  pairs more than 10 cm apart (common-source artefacts discounted).
- **Differentiation (across the scalp):** participation ratio of the channel covariance eigenvalues (how many
  independent spatial patterns the epoch uses), normalised by channel count.
- **R (self-reference):** no validated scalp marker exists. Not tested; stated as a gap rather than proxied.

## Outcome and tests
- Unit: recording (participant x level), measures averaged over its epochs.
- Primary outcome: responsiveness (correct responses / 40) in the same recording.
- Questions: (1) are complexity, integration and differentiation empirically distinct here (rank correlations
  below 0.7)? (2) leave-one-participant-out, does the product of the three predict responsiveness better than
  their sum and better than any one alone? (3) are all three exponents positive?
- MC/HIRM prediction: distinct dimensions, all exponents positive, product at least as good as sum.
- Reported whatever the result. 20 participants means modest power; effects will be shown with intervals.
