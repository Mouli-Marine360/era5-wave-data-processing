"""Extract an hourly ERA5 variable at the nearest grid point.

The script reads one or more NetCDF files, selects the nearest point, removes
duplicate timestamps, reports missing hours, and writes CSV and NetCDF output.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr


VARIABLE_METADATA = {
    "pp1d": ("PP1D_s", "Peak wave period", "s"),
    "mwd": ("MWD_deg", "Mean wave direction", "degree"),
    "swh": ("SWH_m", "Significant wave height", "m"),
}


def find_name(dataset: xr.Dataset, candidates: tuple[str, ...]) -> str:
    """Return the first coordinate/dimension name present in a dataset."""
    for name in candidates:
        if name in dataset.coords or name in dataset.dims:
            return name
    raise KeyError(
        f"None of {candidates} were found. Available coordinates: "
        f"{list(dataset.coords)}"
    )


def normalize_longitude(longitude: float, coordinate: xr.DataArray) -> float:
    """Convert a requested longitude to the dataset's longitude convention."""
    values = np.asarray(coordinate.values)
    if np.nanmin(values) >= 0 and longitude < 0:
        return longitude % 360
    if np.nanmax(values) <= 180 and longitude > 180:
        return ((longitude + 180) % 360) - 180
    return longitude


def extract_file(
    path: Path, variable: str, latitude: float, longitude: float
) -> tuple[xr.DataArray, dict[str, object]]:
    """Extract one variable from one NetCDF file at the nearest grid point."""
    with xr.open_dataset(path, decode_times=True) as dataset:
        if variable not in dataset.data_vars:
            raise KeyError(
                f"Variable '{variable}' is absent from {path.name}. "
                f"Available variables: {list(dataset.data_vars)}"
            )

        lat_name = find_name(dataset, ("latitude", "lat"))
        lon_name = find_name(dataset, ("longitude", "lon"))
        time_name = find_name(dataset, ("time", "valid_time"))
        selected_lon = normalize_longitude(longitude, dataset[lon_name])

        point = dataset[variable].sel(
            {lat_name: latitude, lon_name: selected_lon}, method="nearest"
        ).load()
        actual_lat = float(point[lat_name].values)
        actual_lon = float(point[lon_name].values)

    if time_name != "time":
        point = point.rename({time_name: "time"})
    point = point.reset_coords([lat_name, lon_name], drop=True)
    times = pd.DatetimeIndex(pd.to_datetime(point.time.values))
    record = {
        "file_name": path.name,
        "status": "OK",
        "start_time": times.min(),
        "end_time": times.max(),
        "records": len(times),
        "nan_count": int(point.isnull().sum().item()),
        "minimum": float(point.min(skipna=True).item()),
        "maximum": float(point.max(skipna=True).item()),
        "selected_latitude": actual_lat,
        "selected_longitude": actual_lon,
        "error_message": "",
    }
    return point.rename(variable), record


def run(args: argparse.Namespace) -> None:
    files = sorted(args.input_dir.glob(args.pattern))
    if not files:
        raise FileNotFoundError(
            f"No files matching '{args.pattern}' in {args.input_dir}"
        )

    parts: list[xr.DataArray] = []
    records: list[dict[str, object]] = []
    for index, path in enumerate(files, start=1):
        print(f"Processing {index}/{len(files)}: {path.name}")
        try:
            part, record = extract_file(
                path, args.variable, args.latitude, args.longitude
            )
            parts.append(part)
            records.append(record)
        except Exception as error:
            records.append(
                {
                    "file_name": path.name,
                    "status": "ERROR",
                    "error_message": f"{type(error).__name__}: {error}",
                }
            )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    report = pd.DataFrame(records)
    report.to_csv(args.output_dir / f"{args.variable}_file_report.csv", index=False)
    if (report.status == "ERROR").any():
        raise RuntimeError("One or more files failed; see the file report.")

    combined = xr.concat(parts, dim="time").sortby("time")
    times = pd.DatetimeIndex(pd.to_datetime(combined.time.values))
    duplicate_mask = times.duplicated(keep="first")
    combined = combined.isel(time=~duplicate_mask)
    times = pd.DatetimeIndex(pd.to_datetime(combined.time.values))
    expected = pd.date_range(times.min(), times.max(), freq="1h")
    missing = expected.difference(times)
    pd.DataFrame({"missing_time": missing}).to_csv(
        args.output_dir / f"{args.variable}_missing_times.csv", index=False
    )

    column, long_name, units = VARIABLE_METADATA.get(
        args.variable, (args.variable, args.variable, "unknown")
    )
    combined.attrs.update(long_name=long_name, units=units)
    combined.to_dataset(name=args.variable).to_netcdf(
        args.output_dir / f"{args.variable}_point.nc"
    )
    frame = combined.to_dataframe(name=column).reset_index()
    frame["requested_latitude"] = args.latitude
    frame["requested_longitude"] = args.longitude
    frame["selected_latitude"] = records[0]["selected_latitude"]
    frame["selected_longitude"] = records[0]["selected_longitude"]
    frame.to_csv(args.output_dir / f"{args.variable}_point.csv", index=False)

    print(f"Records: {len(times):,}")
    print(f"Duplicates removed: {int(duplicate_mask.sum()):,}")
    print(f"Missing hours: {len(missing):,}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--variable", required=True)
    parser.add_argument("--latitude", type=float, required=True)
    parser.add_argument("--longitude", type=float, required=True)
    parser.add_argument("--pattern", default="*.nc")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
