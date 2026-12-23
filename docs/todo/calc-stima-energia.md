# Energy-supply cost estimate

Depends on: —
Open questions: Q4, Q5, Q7, Q11

## What
A pure Python (`Decimal`) estimate of the energy-supply cost: offer components
(energy/spread per band × consumption per band, fixed charges, commercialization),
with the index resolved from a scenario PUN for indexed offers. It always
returns the assumptions used.

## Done when
- Pure, tested functions (hand-computed cases: three equal bands, different
  bands, fixed charge, indexed with scenario PUN).
- Non-computable offers go to `non_calcolabili` with a reason, never an
  invented cost.
- Contract documented; tests and `just check` pass.
