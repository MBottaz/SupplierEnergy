# Total cost with regulated components

Depends on: calc-stima-energia, parametri-metadati
Open questions: Q9

## What
Extend the estimate to the estimated total cost, adding the regulated components
from the parameters file (transport, charges, excise, VAT) following the
official Portale Offerte methodology.

## Done when
- The official methodology is found and cited in the code.
- Pure `Decimal` functions and tests on hand-computed cases; comparison with the
  Portale simulator where possible.
- `docs/` and `just check` updated and passing.
