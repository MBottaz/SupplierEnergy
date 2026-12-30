# Total cost with regulated components

Depends on: calc-stima-energia, parametri-metadati
Open questions: Q4

## What
Extend the estimate to the annual expenditure: seller components
(calc-stima-energia) + network tariff + system charges + excise + VAT, following
the official rules cited in `docs/open_questions.md` (verified facts, PDF v4.4
sections 3.1.4–3.1.6 and 3.5).

Open parameters, per band and per BTA band: `sigma1/2/3`, `dis_b*`, `mis`,
`tras`, `uc3`, `uc6*`, `asos_*`, `arim_*`, `dispbt_*`, `acc_*`, `iva_*`. The
customer profile supplies `potenza_kw` and `residente`, which select the BTA
band, the excise threshold and the VAT rate.

## Done when
- The document version, URL and the section of every formula are cited in the
  code and in the docstring of the public function.
- Hand-computed tests: domestic and non-domestic, excise thresholds, VAT base
  including the excise.
- Output is labelled as a scenario estimate (PUN series, not the Portale's
  forward quotations), never as the Portale's own figure.
- `docs/` updated; tests and `just check` pass.
