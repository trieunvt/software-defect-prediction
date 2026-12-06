"""Reproduce EDA tables and figures used by the final report."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def main(output):
    import matplotlib
    matplotlib.use("Agg")
    sys.path.insert(0, str(ROOT))
    from analysis import eda
    import matplotlib.pyplot as plt
    raw, frame = eda.load_raw()
    summary = eda.export_tables(raw, frame, output)
    eda.target_plot(frame, output)
    eda.distributions(frame, output)
    eda.distributions(frame, output, selected=True)
    eda.boxplots(frame, output)
    eda.boxplots(frame, output, selected=True)
    _, _, _, corr, _ = eda.tables(raw, frame)
    eda.correlation_plot(corr, output)
    eda.correlation_plot(corr, output, selected=True)
    eda.target_correlation(corr, output)
    plt.close("all")
    print("Rows:", summary["raw_rows"], "Invalid:", summary["invalid_rows"])
    print("Duplicate rows:", summary["full_duplicate_rows"],
          "Duplicate vectors:", summary["duplicate_feature_vectors"])
    print("Conflicting groups:", summary["conflicting_feature_groups"],
          "Highly correlated pairs:", summary["high_correlation_pairs"])
    print("Saved EDA to", output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "analysis" / "outputs")
    args = parser.parse_args()
    main(args.output.resolve())
