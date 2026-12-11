/-
Multiplicative Composition: Theorem 1 (unit invariance implies the power law).

Source statement: research/UNIT_INVARIANCE_THEOREM.md, section 2.
Order: wo-20261211-ddf91d5b

Everything in this file is checked by the Lean 4 kernel against Mathlib.
There is no `sorry`. `#print axioms` at the bottom lists what each result rests on.
-/
import Mathlib

open Finset

namespace MC

variable {ι : Type*} [Fintype ι]

/-- **Axiom U (unit invariance).** Changing the unit of each dimension separately
(multiplying dimension `i` by `l i > 0`) changes the output by a factor `c` that depends
on the change of units only, never on the state `x`. -/
def UnitInvariant (f : (ι → ℝ) → ℝ) : Prop :=
  ∀ l : ι → ℝ, (∀ i, 0 < l i) →
    ∃ c : ℝ, ∀ x : ι → ℝ, (∀ i, 0 < x i) → f (fun i => l i * x i) = c * f x

/-- **Theorem 1 (strong form).** A positive function on the positive orthant that is
continuous and unit invariant is a power law: `f x = k * ∏ i, x i ^ α i` with `k > 0`.
The product form is a conclusion; it is not assumed. -/
theorem power_law_of_unitInvariant (f : (ι → ℝ) → ℝ)
    (hpos : ∀ x, (∀ i, 0 < x i) → 0 < f x)
    (hcont : ContinuousOn f {x | ∀ i, 0 < x i})
    (hU : UnitInvariant f) :
    ∃ k : ℝ, 0 < k ∧ ∃ α : ι → ℝ,
      ∀ x, (∀ i, 0 < x i) → f x = k * ∏ i, x i ^ α i := by
  classical
  set one : ι → ℝ := fun _ => 1 with hone
  have h1 : 0 < f one := hpos one (fun _ => one_pos)
  -- Step 1: unit invariance gives the multiplicative Cauchy equation.
  have hmul : ∀ l x : ι → ℝ, (∀ i, 0 < l i) → (∀ i, 0 < x i) →
      f (fun i => l i * x i) * f one = f l * f x := by
    intro l x hl hx
    obtain ⟨c, hc⟩ := hU l hl
    have e1 := hc one (fun _ => one_pos)
    have e2 := hc x hx
    have e1' : f l = c * f one := by
      have : (fun i => l i * one i) = l := by funext i; simp [hone]
      rw [this] at e1; exact e1
    rw [e2, e1']; ring
  -- Step 2: pass to logarithmic coordinates, where the equation becomes additive.
  let E : (ι → ℝ) → (ι → ℝ) := fun u i => Real.exp (u i)
  have hE : ∀ u, ∀ i, 0 < E u i := fun u i => Real.exp_pos _
  let G : (ι → ℝ) → ℝ := fun u => Real.log (f (E u)) - Real.log (f one)
  have hE0 : E 0 = one := by funext i; simp [E, hone]
  have hGadd : ∀ u v, G (u + v) = G u + G v := by
    intro u v
    have h := hmul (E u) (E v) (hE u) (hE v)
    have hEuv : (fun i => E u i * E v i) = E (u + v) := by
      funext i; simp [E, Real.exp_add]
    rw [hEuv] at h
    have hl := congrArg Real.log h
    rw [Real.log_mul (hpos _ (hE _)).ne' h1.ne',
      Real.log_mul (hpos _ (hE u)).ne' (hpos _ (hE v)).ne'] at hl
    simp only [G]; linarith
  have hGcont : Continuous G := by
    have hEc : Continuous E :=
      continuous_pi (fun i => Real.continuous_exp.comp (continuous_apply i))
    have hfE : Continuous (fun u => f (E u)) := hcont.comp_continuous hEc (fun u => hE u)
    exact (hfE.log (fun u => (hpos _ (hE u)).ne')).sub continuous_const
  -- Step 3: a continuous additive map on a real vector space is linear.
  let Gadd : (ι → ℝ) →+ ℝ := AddMonoidHom.mk' G hGadd
  let L : (ι → ℝ) →L[ℝ] ℝ := Gadd.toRealLinearMap hGcont
  have hL : ∀ u, L u = G u := fun _ => rfl
  refine ⟨f one, h1, fun i => L (fun j => if i = j then 1 else 0), ?_⟩
  intro x hx
  -- Step 4: read the linear map off on the basis and exponentiate.
  have hsum : G (fun i => Real.log (x i)) =
      ∑ i, Real.log (x i) * L (fun j => if i = j then 1 else 0) := by
    rw [← hL]
    have := LinearMap.pi_apply_eq_sum_univ (L : (ι → ℝ) →ₗ[ℝ] ℝ) (fun i => Real.log (x i))
    simpa [smul_eq_mul] using this
  have hElog : E (fun i => Real.log (x i)) = x := by
    funext i; simp [E, Real.exp_log (hx i)]
  have hlog : Real.log (f x) =
      Real.log (f one) + ∑ i, Real.log (x i) * L (fun j => if i = j then 1 else 0) := by
    have := hsum
    simp only [G, hElog] at this
    linarith
  have hfx : 0 < f x := hpos x hx
  calc f x = Real.exp (Real.log (f x)) := (Real.exp_log hfx).symm
    _ = Real.exp (Real.log (f one)) *
          Real.exp (∑ i, Real.log (x i) * L (fun j => if i = j then 1 else 0)) := by
        rw [hlog, Real.exp_add]
    _ = f one * ∏ i, x i ^ L (fun j => if i = j then 1 else 0) := by
        rw [Real.exp_log h1, Real.exp_sum]
        congr 1
        refine Finset.prod_congr rfl (fun i _ => ?_)
        rw [Real.rpow_def_of_pos (hx i)]

/-- **Necessity gives positive exponents.** If a power law is strictly increasing in
dimension `i` (doubling that dimension from the all-ones state raises the output),
then the exponent of that dimension is positive. -/
theorem exponent_pos_of_increasing [DecidableEq ι] (k : ℝ) (hk : 0 < k) (α : ι → ℝ) (i : ι)
    (hinc : k * ∏ j, (Function.update (fun _ : ι => (1 : ℝ)) i 2 j) ^ α j
              > k * ∏ j, ((fun _ : ι => (1 : ℝ)) j) ^ α j) :
    0 < α i := by
  classical
  have hR : (∏ j, ((fun _ : ι => (1 : ℝ)) j) ^ α j) = 1 := by simp
  have hLp : (∏ j, (Function.update (fun _ : ι => (1 : ℝ)) i 2 j) ^ α j) = (2 : ℝ) ^ α i := by
    rw [Finset.prod_eq_single i]
    · simp
    · intro j _ hji; simp [Function.update_of_ne hji]
    · intro h; exact absurd (Finset.mem_univ i) h
  rw [hR, hLp, mul_one] at hinc
  have h2 : (1 : ℝ) < (2 : ℝ) ^ α i := by
    have := (lt_mul_iff_one_lt_right hk).mp hinc
    exact this
  by_contra hneg
  have : (2 : ℝ) ^ α i ≤ 1 :=
    Real.rpow_le_one_of_one_le_of_nonpos (by norm_num) (not_lt.mp hneg)
  linarith

/-- **Zero-collapse is a consequence.** With a positive exponent on dimension `i`,
the power law is zero whenever dimension `i` is zero. -/
theorem zero_collapse (k : ℝ) (α : ι → ℝ) (i : ι) (hα : 0 < α i)
    (x : ι → ℝ) (hx : x i = 0) :
    k * ∏ j, x j ^ α j = 0 := by
  have : (∏ j, x j ^ α j) = 0 :=
    Finset.prod_eq_zero (Finset.mem_univ i) (by rw [hx, Real.zero_rpow hα.ne'])
  rw [this, mul_zero]

/-- **Theorem 1, assembled.** Positive, continuous, unit invariant, and increasing in
every dimension (doubling any one dimension from the all-ones state raises the output):
then `f` is a power law with every exponent positive, and so it collapses to zero when
any dimension is zero. This is the statement cited in the papers. -/
theorem multiplicative_composition [DecidableEq ι] (f : (ι → ℝ) → ℝ)
    (hpos : ∀ x, (∀ i, 0 < x i) → 0 < f x)
    (hcont : ContinuousOn f {x | ∀ i, 0 < x i})
    (hU : UnitInvariant f)
    (hinc : ∀ i, f (Function.update (fun _ : ι => (1 : ℝ)) i 2) > f (fun _ => 1)) :
    ∃ k : ℝ, 0 < k ∧ ∃ α : ι → ℝ, (∀ i, 0 < α i) ∧
      (∀ x, (∀ i, 0 < x i) → f x = k * ∏ i, x i ^ α i) ∧
      (∀ x : ι → ℝ, ∀ i, x i = 0 → k * ∏ j, x j ^ α j = 0) := by
  obtain ⟨k, hk, α, hα⟩ := power_law_of_unitInvariant f hpos hcont hU
  have hαpos : ∀ i, 0 < α i := by
    intro i
    apply exponent_pos_of_increasing k hk α i
    have hupd : ∀ j, 0 < Function.update (fun _ : ι => (1 : ℝ)) i 2 j := by
      intro j
      by_cases h : j = i
      · subst h; simp
      · simp [Function.update_of_ne h]
    have e1 := hα _ hupd
    have e2 := hα (fun _ => 1) (fun _ => one_pos)
    rw [← e1, ← e2]
    exact hinc i
  exact ⟨k, hk, α, hαpos, hα, fun x i hx => zero_collapse k α i (hαpos i) x hx⟩

/-- The power law satisfies Axiom U (so Theorem 1 is an "if and only if"). -/
theorem unitInvariant_of_power_law (k : ℝ) (α : ι → ℝ) :
    UnitInvariant (fun x : ι → ℝ => k * ∏ i, x i ^ α i) := by
  intro l hl
  refine ⟨∏ i, l i ^ α i, fun x hx => ?_⟩
  have : (∏ i, (l i * x i) ^ α i) = (∏ i, l i ^ α i) * ∏ i, x i ^ α i := by
    rw [← Finset.prod_mul_distrib]
    exact Finset.prod_congr rfl (fun i _ => Real.mul_rpow (hl i).le (hx i).le)
  simp only [this]; ring

/-- **The harmonic mean is not unit invariant.** `H x y = 2xy/(x+y)` is zero-collapsing,
continuous, increasing and homogeneous, yet doubling the unit of `x` alone does not
rescale it by a constant. So it is excluded by Axiom U and by nothing weaker. -/
theorem harmonic_mean_not_unitInvariant :
    ¬ ∃ c : ℝ, ∀ x y : ℝ, 0 < x → 0 < y →
        2 * (2 * x) * y / (2 * x + y) = c * (2 * x * y / (x + y)) := by
  rintro ⟨c, hc⟩
  have h1 := hc 1 1 one_pos one_pos
  have h2 := hc 1 2 one_pos two_pos
  norm_num at h1 h2
  linarith

end MC

#print axioms MC.power_law_of_unitInvariant
#print axioms MC.exponent_pos_of_increasing
#print axioms MC.zero_collapse
#print axioms MC.multiplicative_composition
#print axioms MC.unitInvariant_of_power_law
#print axioms MC.harmonic_mean_not_unitInvariant
