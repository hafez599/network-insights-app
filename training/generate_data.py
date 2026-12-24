"""Generate synthetic network session records."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

REGIONS = ["cairo", "giza", "alexandria", "delta", "upper_egypt"]
OPERATORS = ["operator_a", "operator_b", "operator_c"]


def generate(rows: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    # 30 days of sessions
    seconds = rng.integers(0, 30 * 24 * 3600, rows)
    timestamp = pd.Timestamp("2026-11-01") + pd.to_timedelta(np.sort(seconds), unit="s")

    region = rng.choice(REGIONS, rows, p=[0.35, 0.20, 0.18, 0.17, 0.10])
    operator = rng.choice(OPERATORS, rows, p=[0.45, 0.35, 0.20])

    # Evening hours are congested: higher latency, lower throughput
    busy = ((timestamp.hour >= 18) & (timestamp.hour <= 23)).astype(float)
    latency = rng.lognormal(np.log(60), 0.6, rows) * (1 + 0.5 * busy)
    latency *= np.where(region == "upper_egypt", 1.3, 1.0)
    throughput = rng.lognormal(np.log(20), 0.6, rows) * (1 - 0.3 * busy)  # Mbps

    # The pattern the model has to learn
    score = (
        -4.2
        + 1.4 * np.log(latency / 60)
        - 1.1 * np.log(throughput / 20)
        + 0.5 * (region == "upper_egypt")
        + 0.3 * (operator == "operator_c")
    )
    probability = 1 / (1 + np.exp(-score))
    dropped = (rng.random(rows) < probability).astype(int)

    return pd.DataFrame(
        {
            "timestamp": timestamp,
            "region": region,
            "operator": operator,
            "latency_ms": latency.round(1),
            "throughput": throughput.round(2),
            "dropped": dropped,
        }
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=50_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data/sessions.csv")
    args = parser.parse_args()

    df = generate(args.rows, args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"{len(df)} rows -> {args.out}, drop rate {df.dropped.mean():.1%}")
