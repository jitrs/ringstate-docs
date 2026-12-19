# Healthcare & Clinical Telemetry Preset Attributions & Licenses

The example script in `examples/healthcare/` is a clean-room `ringstate` DSL formulation based on published clinical early-warning scoring standards and open biomedical challenge conventions.

## ICU Early Warning Score — NHS NEWS2 (`icu_news2.txt`)

- **Upstream References**:
  - Royal College of Physicians (2017), *National Early Warning Score (NEWS) 2: Standardising the assessment of acute-illness severity in the NHS* (published clinical scoring standard)
  - PhysioNet / Computing in Cardiology Challenge 2019 — *Early Prediction of Sepsis from Clinical Data* (<https://physionet.org/content/challenge-2019/>, MIT License / CC-BY 4.0)
- **Notes**: Computes hemodynamic Shock Index (`HR / SBP`), 12-interval vital-sign baselines and deterioration slopes (`SLOPE`), piecewise NHS NEWS2 sub-scores (`IF`) and total score, critical escalation alerts, and ward cross-patient triage priority ranking.
