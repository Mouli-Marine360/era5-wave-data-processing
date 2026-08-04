# ERA5 Wave Data Processing

Reusable Python tools for extracting and quality-checking ERA5 wave variables
from collections of NetCDF files.

## Features

- Nearest-grid-point extraction for PP1D, MWD, SWH, or another variable
- Support for common ERA5 coordinate names and longitude conventions
- Automatic sorting and duplicate-timestamp removal
- Missing-hour and per-file quality-control reports
- CSV and NetCDF output
- Master-database creation by timestamp

## Repository structure

```text
scripts/
  extract_era5_point.py
  build_master_database.py
requirements.txt
```

Large ERA5 files and generated outputs are intentionally excluded from this
repository.

## Installation

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

## Extract a variable

```bash
python scripts/extract_era5_point.py \
  --input-dir path/to/netcdf/files \
  --output-dir outputs/pp1d \
  --variable pp1d \
  --latitude 8.5 \
  --longitude 76.5
```

Repeat the command with `--variable mwd` and `--variable swh` for the other
wave parameters. The requested coordinate can be changed for any study area.

## Build a master database

```bash
python scripts/build_master_database.py \
  --pp1d outputs/pp1d/pp1d_point.csv \
  --mwd outputs/mwd/mwd_point.csv \
  --swh outputs/swh/swh_point.csv \
  --output outputs/master_wave_database.csv
```

## Data source

This project is designed for wave parameters from the ECMWF ERA5 reanalysis.
Users must obtain ERA5 data independently and follow the applicable Copernicus
Climate Data Store terms and citation guidance.

## Notes

- Wave direction is retained in degrees and must be analysed with circular
  statistical methods when calculating directional means.
- The nearest ERA5 grid point may differ from the requested coordinate; both
  coordinates are recorded in the CSV output.
- Quality-control reports should be reviewed before downstream analysis.

## Author

Moulidharan S — Coastal & Ocean Modelling Researcher

[LinkedIn](https://www.linkedin.com/in/mouli-dharan-s-641711254)
