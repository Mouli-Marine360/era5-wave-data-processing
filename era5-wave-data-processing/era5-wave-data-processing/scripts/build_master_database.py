"""Merge extracted PP1D, MWD and SWH CSV files by timestamp."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


def read_series(path: Path, output_name: str, alternatives: list[str]) -> pd.DataFrame:
    frame = pd.read_csv(path, low_memory=False)
    time_name = next(
        (name for name in ("time", "Time", "valid_time", "Datetime") if name in frame),
        None,
    )
    value_name = next((name for name in alternatives if name in frame), None)
    if time_name is None or value_name is None:
        raise KeyError(f"Required columns were not found in {path}")
    result = frame[[time_name, value_name]].rename(
        columns={time_name: "time", value_name: output_name}
    )
    result["time"] = pd.to_datetime(result["time"], errors="raise")
    return result.drop_duplicates("time").sort_values("time")


def run(args: argparse.Namespace) -> None:
    pp1d = read_series(args.pp1d, "PP1D_s", ["PP1D_s", "pp1d", "PWP_s"])
    mwd = read_series(args.mwd, "MWD_deg", ["MWD_deg", "mwd"])
    swh = read_series(args.swh, "SWH_m", ["SWH_m", "swh"])

    master = pp1d.merge(mwd, on="time", how="outer", validate="one_to_one")
    master = master.merge(swh, on="time", how="outer", validate="one_to_one")
    master = master.sort_values("time").reset_index(drop=True)

    expected = pd.date_range(master.time.min(), master.time.max(), freq="1h")
    missing = expected.difference(pd.DatetimeIndex(master.time))
    master["year"] = master.time.dt.year
    master["month"] = master.time.dt.month
    master["day"] = master.time.dt.day
    master["hour"] = master.time.dt.hour

    args.output.parent.mkdir(parents=True, exist_ok=True)
    master.to_csv(args.output, index=False, float_format="%.4f")
    pd.DataFrame({"missing_time": missing}).to_csv(
        args.output.with_name(f"{args.output.stem}_missing_times.csv"), index=False
    )
    print(f"Saved {len(master):,} records to {args.output}")
    print(f"Missing hours: {len(missing):,}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pp1d", type=Path, required=True)
    parser.add_argument("--mwd", type=Path, required=True)
    parser.add_argument("--swh", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
