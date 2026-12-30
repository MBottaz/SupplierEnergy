# Energy-supply cost estimate

Depends on: —
Open questions: Q3, Q4, Q5

## What
Pure Python (`Decimal`) estimate of the seller's energy cost for the electricity
supply contract, domestic and non-domestic (`tipo_cliente` `01`/`02` only),
following the official rules cited in `docs/open_questions.md` (verified facts).
Inputs: consumption per band, `potenza_kw`, snapshot date.

Prices come from `componente`, with the decoded `unita_misura` (`01` €/anno,
`02` €/kW, `03` €/kWh, `05` €) and the decoded `fascia`.

- **Fixed (`tipo_offerta=01`)**: the €/kWh components of `macroarea` `04`
  (prezzo quota energia) and `06` (FER) per band, plus the €/anno components of
  `macroarea` `01` and the € ones of `05`. `idx_prezzo_energia` is ignored: on
  fixed offers it is vestigial.
- **Variable (`02`)**: per band, `prezzo = indice × (1 + lambda) ×
  RiferimentiPrezzoEnergia/COEFFICIENTE + spread`, where the spread is the sum
  of the €/kWh components of that band (they may live in `04`, `06` or `02`:
  the seller decides) and the index is counted **once** per band, never per
  component.
- **Index**: `IDX_PREZZO_ENERGIA` `12` (PUN mensile, the great majority) from
  the `PUN_MENSILE` series; `01` (trimestrale) and `08` (bimestrale) take the
  mean of the months in the period, declared in `ipotesi`. Any other index is
  `non_calcolabile`.
- **Bands** (`TIPOLOGIA_FASCE`, equal to the component `fascia` structure): `01`
  → F1, `03` → F1/F2/F3, `91` → F1 and F23 (`fascia` `91` = F2+F3), `07` →
  Peak as F1 and `08` as F23. Weights: domestic 33/31/36, non-domestic 44/24/32;
  F23 = F2 + F3.
- **Dispacciamento**: `01`/`02`/`14`/`15` from `parametro`, `99` from
  `VALORE_DISP`, `13` adds the fixed `dispbt_*`; every other code is ignored.
  A list with several priced codes or none is `non_calcolabile` (Q3).
- **Sconti**: only `VALIDITA` `01`/`02` with `CONDIZIONE_APPLICAZIONE` `00`,
  placed before or after VAT by `IVA_SCONTO`; needs structured blocks (TD6), so
  until then they are ignored and reported in `ipotesi` with their count.

## Done when
- Hand-computed tests: three equal bands, different bands, fixed charge, indexed
  with a scenario PUN, biorario `91`, Peak/OffPeak `07`.
- `non_calcolabili` carries a reason code, never an invented cost.
- Output always returns the assumptions (`ipotesi`): band weights, index and
  period, ignored sconti count, source snapshot date.
- Functions live in the `offerte` library, no SQL, no network; contract
  documented; tests and `just check` pass.
