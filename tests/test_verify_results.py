"""Regression checks against the published November 2026 benchmark results."""

import csv
from pathlib import Path
import tempfile
import unittest

from analysis.verify_results import calculate_results, load_measurements


DATA_FILE = Path(__file__).resolve().parents[1] / "evidence" / "build-times.csv"


class BenchmarkVerificationTests(unittest.TestCase):
    def test_published_results_match_raw_data(self) -> None:
        measurements = load_measurements(DATA_FILE)
        results = calculate_results(measurements)

        self.assertEqual(len(measurements["single-stage"]), 5)
        self.assertEqual(len(measurements["multi-stage"]), 5)
        self.assertAlmostEqual(results["baseline_mean"], 99.8716, places=4)
        self.assertAlmostEqual(results["optimised_mean"], 68.3794, places=4)
        self.assertAlmostEqual(results["baseline_sd"], 3.2769, places=4)
        self.assertAlmostEqual(results["optimised_sd"], 7.9146, places=4)
        self.assertAlmostEqual(results["reduction_percent"], 31.5327, places=4)
        self.assertAlmostEqual(results["welch_t"], 8.2206, places=4)
        self.assertAlmostEqual(results["welch_df"], 5.3322, places=4)
        self.assertAlmostEqual(results["welch_p"], 0.0003175, places=6)
        self.assertAlmostEqual(results["ci_lower"], 21.8263, places=4)
        self.assertAlmostEqual(results["ci_upper"], 41.1581, places=4)
        self.assertEqual(results["mann_whitney_u"], 25)
        self.assertAlmostEqual(results["mann_whitney_p"], 0.0079365, places=7)
        self.assertAlmostEqual(results["baseline_shapiro_w"], 0.8668, places=4)
        self.assertAlmostEqual(results["baseline_shapiro_p"], 0.2536, places=4)
        self.assertAlmostEqual(results["optimised_shapiro_w"], 0.9296, places=4)
        self.assertAlmostEqual(results["optimised_shapiro_p"], 0.5934, places=4)

    def test_duplicate_run_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "build-times.csv"
            with DATA_FILE.open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            rows[1]["run_in_batch"] = "1"
            self._write_csv(path, rows)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_measurements(path)

    def test_missing_run_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "build-times.csv"
            with DATA_FILE.open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            self._write_csv(path, rows[:-1])
            with self.assertRaisesRegex(ValueError, "missing runs"):
                load_measurements(path)

    def test_non_finite_elapsed_time_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "build-times.csv"
            with DATA_FILE.open(encoding="utf-8", newline="") as file:
                rows = list(csv.DictReader(file))
            rows[0]["elapsed_seconds"] = "nan"
            self._write_csv(path, rows)
            with self.assertRaisesRegex(ValueError, "positive and finite"):
                load_measurements(path)

    @staticmethod
    def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
        with path.open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=[
                "configuration", "run_in_batch", "elapsed_seconds"
            ])
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    unittest.main()
