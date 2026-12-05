"""Recalculate Pettopia Docker build-time results from the recorded CSV."""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
from statistics import mean, stdev, variance

from scipy import stats


DATA_FILE = Path(__file__).resolve().parents[1] / "evidence" / "build-times.csv"
CONFIGURATIONS = ("single-stage", "multi-stage")
REQUIRED_RUNS = set(range(1, 6))
COLUMNS = ["configuration", "run_in_batch", "elapsed_seconds"]


def load_measurements(path: Path) -> dict[str, list[float]]:
    """Load five positive, finite elapsed times per configuration in run order."""
    measurements: dict[str, dict[int, float]] = {
        configuration: {} for configuration in CONFIGURATIONS
    }

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"Expected CSV columns: {', '.join(COLUMNS)}")

        for line_number, row in enumerate(reader, start=2):
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Line {line_number}: wrong number of CSV fields")

            configuration = row["configuration"]
            if configuration not in measurements:
                raise ValueError(f"Line {line_number}: unknown configuration {configuration!r}")

            try:
                run = int(row["run_in_batch"])
                seconds = float(row["elapsed_seconds"])
            except ValueError as exc:
                raise ValueError(f"Line {line_number}: invalid run number or elapsed time") from exc

            if run not in REQUIRED_RUNS:
                raise ValueError(f"Line {line_number}: run number must be between 1 and 5")
            if not math.isfinite(seconds) or seconds <= 0:
                raise ValueError(f"Line {line_number}: elapsed time must be positive and finite")
            if run in measurements[configuration]:
                raise ValueError(f"Line {line_number}: duplicate {configuration} run {run}")

            measurements[configuration][run] = seconds

    for configuration, runs in measurements.items():
        if set(runs) != REQUIRED_RUNS:
            missing = sorted(REQUIRED_RUNS - set(runs))
            raise ValueError(f"{configuration} is missing runs: {missing}")

    return {
        configuration: [measurements[configuration][run] for run in sorted(REQUIRED_RUNS)]
        for configuration in CONFIGURATIONS
    }


def calculate_results(measurements: dict[str, list[float]]) -> dict[str, float]:
    """Use independent-samples tests; run numbers are not matched pairs."""
    baseline = measurements["single-stage"]
    optimised = measurements["multi-stage"]
    baseline_mean = mean(baseline)
    optimised_mean = mean(optimised)
    difference = baseline_mean - optimised_mean

    # Welch-Satterthwaite degrees of freedom for unequal sample variances.
    a = variance(baseline) / len(baseline)
    b = variance(optimised) / len(optimised)
    standard_error = math.sqrt(a + b)
    degrees_freedom = (a + b) ** 2 / (
        a**2 / (len(baseline) - 1) + b**2 / (len(optimised) - 1)
    )
    margin = stats.t.ppf(0.975, df=degrees_freedom) * standard_error

    baseline_normality = stats.shapiro(baseline)
    optimised_normality = stats.shapiro(optimised)
    welch = stats.ttest_ind(baseline, optimised, equal_var=False, alternative="two-sided")
    mann_whitney = stats.mannwhitneyu(
        baseline, optimised, alternative="two-sided", method="exact"
    )

    return {
        "baseline_mean": baseline_mean,
        "optimised_mean": optimised_mean,
        "baseline_sd": stdev(baseline),
        "optimised_sd": stdev(optimised),
        "mean_difference": difference,
        "reduction_percent": difference / baseline_mean * 100,
        "baseline_shapiro_w": float(baseline_normality.statistic),
        "baseline_shapiro_p": float(baseline_normality.pvalue),
        "optimised_shapiro_w": float(optimised_normality.statistic),
        "optimised_shapiro_p": float(optimised_normality.pvalue),
        "welch_t": float(welch.statistic),
        "welch_df": degrees_freedom,
        "welch_p": float(welch.pvalue),
        "ci_lower": difference - margin,
        "ci_upper": difference + margin,
        "mann_whitney_u": float(mann_whitney.statistic),
        "mann_whitney_p": float(mann_whitney.pvalue),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--csv",
        type=Path,
        default=DATA_FILE,
        help="Path to build-times.csv (default: repository evidence/build-times.csv)",
    )
    args = parser.parse_args()

    try:
        measurements = load_measurements(args.csv)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    result = calculate_results(measurements)
    print("Pettopia Docker build-time verification (5 runs per configuration)")
    print(
        f"Baseline:    mean {result['baseline_mean']:.4f} s, "
        f"sample SD {result['baseline_sd']:.4f} s"
    )
    print(
        f"Multi-stage: mean {result['optimised_mean']:.4f} s, "
        f"sample SD {result['optimised_sd']:.4f} s"
    )
    print(f"Mean difference (baseline - multi-stage): {result['mean_difference']:.4f} s")
    print(f"Observed mean reduction: {result['reduction_percent']:.2f}%")
    print(
        f"Shapiro-Wilk baseline:    W={result['baseline_shapiro_w']:.4f}, "
        f"p={result['baseline_shapiro_p']:.4f}"
    )
    print(
        f"Shapiro-Wilk multi-stage: W={result['optimised_shapiro_w']:.4f}, "
        f"p={result['optimised_shapiro_p']:.4f}"
    )
    print(
        f"Welch's t-test (two-sided): t={result['welch_t']:.4f}, "
        f"df={result['welch_df']:.4f}, p={result['welch_p']:.6f}"
    )
    print(
        f"95% CI for mean difference: [{result['ci_lower']:.4f}, "
        f"{result['ci_upper']:.4f}] s"
    )
    print(
        f"Exact Mann-Whitney U (two-sided): U={result['mann_whitney_u']:.0f}, "
        f"p={result['mann_whitney_p']:.5f}"
    )
    print("Note: Sequential, independent batches; not paired or fully controlled.")
    print("These observations do not isolate the Dockerfile's causal effect on build time.")


if __name__ == "__main__":
    main()
