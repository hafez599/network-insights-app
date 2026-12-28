# Training

The training folder generates synthetic session data and trains the model
served by the API.

## Files and inputs

| File | Purpose |
|---|---|
| `generate_data.py` | Creates the CSV dataset. |
| `train.py` | Preprocesses data, fits/evaluates the model, and logs/registers it in MLflow. |
| `requirements.txt` | Pins MLflow, scikit-learn, pandas, and NumPy. |

Pinned dependencies: MLflow `3.19.0`, scikit-learn `1.10.0`, pandas `3.1.2`,
and NumPy `2.5.5`. Training files do not declare a Python version.

Generate data from the repository root:

```bash
python training/generate_data.py --rows 50000 --seed 42 --out data/sessions.csv
```

Options: `--rows` defaults to `50000`, `--seed` to `42`, and `--out` to
`data/sessions.csv`. The generator creates the output directory if needed.
Columns are `timestamp`, `region`, `operator`, `latency_ms`, `throughput`,
`dropped`. Regions: `cairo`, `giza`, `alexandria`, `delta`, `upper_egypt`.
Operators: `operator_a`, `operator_b`, `operator_c`.

The generator samples timestamps across 30 days from `2026-11-01`, applies an
evening effect to latency and throughput, and creates a synthetic binary drop
label. The CSV is generated local data; `/data` is ignored by Git.

## Model and evaluation

The model inputs are:

- Categorical: `region`, `operator`; one-hot encoded with unknown values
  ignored.
- Numeric: `latency_ms`, `throughput`; standardized.
- Target: `dropped`; `timestamp` is not used as a feature.

The pipeline uses `LogisticRegression(C=args.c, max_iter=1000)` wrapped by
`TunedThresholdClassifierCV(scoring="f1")`. The tuned threshold is used for
the boolean prediction; `predict_proba` still returns a probability.

Training splits data 80/20 with stratification and `random_state=42`. It logs
PR AUC, ROC AUC, precision, recall, and F1, plus model name, `C`, row count,
drop rate, and threshold. These metrics evaluate the held-out rows. The
synthetic dataset is not production evidence.

## MLflow and model output

Training reads `MLFLOW_TRACKING_URI`; its default is
`http://localhost:5000`. It uses experiment `network-quality`, registers the
model as `drop-predictor`, and prints its registered version. The model
artifact is stored through MLflow; there is no local artifact output path in
the script.

The script assigns the `champion` alias only when no alias exists. It does not
compare or promote later versions. The API loads a numeric version through
`MODEL_VERSION`, not the alias.

TODO: document/start the required MLflow server and artifact store. `mlflow.db`
is present in the repository, but no server command or configuration connects
it to a running service.

## Run from scratch

Run from the repository root:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r training/requirements.txt
python training/generate_data.py --rows 50000 --seed 42 --out data/sessions.csv
export MLFLOW_TRACKING_URI=http://localhost:5000
python training/train.py --data data/sessions.csv --c 1.0
```

`train.py` options: `--data` (default `data/sessions.csv`) and `--c` (default
`1.0`). Before training, provide a compatible MLflow tracking/model-registry
service. No training-specific tests are included; the repository pytest suite
tests the API.

If training fails, verify the CSV columns, tracking URI, registry support, and
artifact-store access.
