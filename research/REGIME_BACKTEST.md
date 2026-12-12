# Regime Backtest: did history reward fixing the weakest link?

**Created:** 2026-12-10
**Order:** wo-20261211-51a26a65
**Script:** `data/tests/regime_backtest.py` (runs in about 2 minutes on a laptop-class CPU)
**Results:** `data/results/regime_backtest_results.json`
**Data:** V-Dem country-year dataset, vdemdata R package (`data/vdem.RData`, github.com/vdeminstitute/vdemdata). Not committed (34 MB).
**Verdict:** NULL. History, as V-Dem measures it, cannot tell additive from multiplicative composition through later economic outcomes. Not a refutation; a power failure with a clear cause.

---

## The question

A country improves its five democracy components (freedom of expression, freedom of association, suffrage, clean elections, elected officials) over five years. Holding the total amount of improvement fixed, does it matter where the improvement went?

- Additive composition: no. Only the total matters.
- Multiplicative composition (MC): yes. Gains in the weakest component are worth the most.

Outcomes come from outside V-Dem's own coding: GDP per person (Fariss et al. / Maddison), life expectancy, and civil war onset. The improvement window (t to t+5) and the outcome window (t+5 to t+15) do not overlap.

Sample: 4,817 five-year windows, 201 countries, start years 1790 to 2010.

## Results

**1. Democratic improvement does predict growth.** Either score alone: a one-standard-deviation improvement over five years is followed by about 1.2% more GDP per person ten years later (additive p = 0.002, multiplicative p = 0.002, country and decade fixed effects, clustered by country). Life expectancy and civil war onset: no relationship.

**2. The two scores cannot be told apart.** The change in the additive score and the change in the multiplicative score are correlated at 0.97. In levels, 0.98. Raced against each other, neither wins in any specification (growth, life expectancy; with and without country fixed effects; post-1945 only; three choices of floor for zero values). R-squared is identical to the fourth decimal place whichever score is used. The one pair of "significant" coefficients (civil war onset, no fixed effects) has opposite signs of equal size, the signature of two nearly identical variables, and disappears with fixed effects.

**3. History almost never runs the discriminating experiment.** Of 1,070 windows with a real improvement, 339 put most of the gain into the weakest component and only 46 into the strongest. The strongest component is usually near its ceiling, so there is little room to improve it. Matched on total gain and starting level, the weakest-first windows grew 8.3 points less (95% interval -21.9 to +11.9): no evidence either way.

**4. The learned simulator does not discriminate either.** A gradient-boosted model, told nothing about adding or multiplying, was trained to predict 10-year growth from the component levels (out-of-sample R-squared 0.18, holding out whole countries). Giving every country the same improvement budget:

| Allocation | Predicted 10-year log growth |
|---|---|
| Even across all five | 0.131 |
| Strongest first | 0.143 |
| Weakest first | 0.144 |

Weakest-first beats even by 1.4% of GDP, but beats strongest-first by only 0.1%. A plain additive linear model also ranks weakest-first on top, so the simulator's preference comes from which components matter (suffrage and clean elections are most often the weakest), not from the shape of the composition.

## What this means

- **This is not evidence against MC.** It is a test without power. Democracy components rise and fall together, so their sum and their product carry the same information about the economy.
- **It is evidence against citing economic history for the O-Ring inversion.** Paper 3 should not claim that history shows weakest-first allocation produces more growth. This data cannot show that.
- **The discriminating evidence is where the scores disagree.** Paper 4's hidden-zero result (2,586 country-years with additive above 0.5 and multiplicative below 0.1; 91.1% stayed autocratic at five years) tests the composed property directly, and that is where the two scores diverge. Economic outcomes ten years out are too far downstream to see it.
- **Confound to note:** the weakest component is suffrage in 1,795 windows, mostly before 1920. "Weakest-first" is partly "extending the vote", which is tied to an era. Decade fixed effects absorb some of this.

## What would discriminate

1. A domain where components move independently, so the two scores diverge often (firm-level inputs, agriculture trials, the concrete data).
2. Outcomes closer to the composed property: regime breakdown, coups, protest repression, measured from sources independent of V-Dem's components.
3. A mechanism-based simulator whose rules come from how the parts interact, not from a fitted composition rule. Any simulator built on a multiplicative rule will favour weakest-first by construction (WHETSTONE Attack 2).
