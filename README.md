# Was Norway really an underdog?

Expanded retrospective international soccer forecasting study. Original notebook and raw CSV are retained. Run from repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run_analysis.py
python -m http.server 8000
```

Open http://localhost:8000. GitHub Pages serves the root index.html and generated data.json; commit outputs as well.

## Design
2024 initial training, 2025 walk-forward validation, 2026 walk-forward test through July 11. Same-day matches are excluded from training. Select the Poisson specification by validation log loss, then hold settings fixed while updating strengths using earlier results. Baselines: historical outcome frequency, basic Poisson, opponent-adjusted Poisson. Weighted grid: 180/365/730 day half-lives, friendly weights .25/.5/1, venue on/off; six pseudo-matches fixed. Venue adjustment is a pooled scoring-ratio proxy. Unseen teams receive average strengths. Multiclass Brier is summed over three classes (range 0–2). Norway case study uses a separate frozen June 10 cutoff. Dataset scores are used as recorded; verify regulation-time definitions before any market comparison. No betting threshold is optimized or evaluated. The 2026 period is retrospective and partly previously examined.

Outputs: validation.csv, test_metrics.csv, test_predictions.csv, data.json. AI assistance: ChatGPT helped implement the expanded model, evaluation and site. Original sources and analysis are in the retained notebook.

## Editorial website
The original article design and interactive lab are restored. `story_context.json` preserves original qualifying scores, match results and dated market quotes; `run_analysis.py` regenerates all forecast scenarios and validation data in `data.json`. No betting threshold or simulated stakes are used.
