"""Raw data: flights (BTS on-time records) and daily weather (NOAA GHCN-Daily).

    python -m hedge.data      # downloads winter months 2022-2023 + station files

Flights: every domestic flight by the large US airlines, from a public mirror of
the BTS Reporting Carrier On-Time Performance table (Hugging Face,
NunoBatista/bts-ontime-2022-2023). Weather: NOAA's daily station records, one
file per airport weather station.
"""
from __future__ import annotations

import glob
import os

import pandas as pd
import requests

BTS_URL = "https://huggingface.co/datasets/NunoBatista/bts-ontime-2022-2023/resolve/main/data/bts_{y}_{m:02d}.csv.gz"
NOAA_URL = "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{st}.csv"
WINTER = [(y, m) for y in (2022, 2023) for m in (1, 2, 11, 12)]
COLS = ["FL_DATE", "OP_UNIQUE_CARRIER", "ORIGIN", "DEST", "CRS_DEP_TIME", "CANCELLED", "DEP_DELAY", "ARR_DELAY", "DIVERTED"]

# airport -> NOAA GHCN-Daily station at (or next to) the airport
STATIONS = {
    "ATL": "USW00013874", "ORD": "USW00094846", "MDW": "USW00014819", "MSP": "USW00014922", "BOS": "USW00014739",
    "DEN": "USW00003017", "DTW": "USW00094847", "PHL": "USW00013739", "DCA": "USW00013743", "IAD": "USW00093738",
    "BWI": "USW00093721", "SEA": "USW00024233", "PIT": "USW00094823", "MKE": "USW00014839", "LGA": "USW00014732",
    "JFK": "USW00094789", "EWR": "USW00014734", "CLE": "USW00014820", "CVG": "USW00093814", "STL": "USW00013994",
    "IND": "USW00093819", "CMH": "USW00014821", "BDL": "USW00014740", "MCI": "USW00003947", "OMA": "USW00014942",
    "SLC": "USW00024127", "SDF": "USW00093821", "BNA": "USW00013897", "CLT": "USW00013881", "RDU": "USW00013722",
    "RIC": "USW00013740", "SJU": "RQW00011641",
}


def download(root: str = "data"):
    os.makedirs(f"{root}/bts", exist_ok=True)
    os.makedirs(f"{root}/noaa", exist_ok=True)
    s = requests.Session()
    for y, m in WINTER:
        p = f"{root}/bts/bts_{y}_{m:02d}.csv.gz"
        if not os.path.exists(p):
            r = s.get(BTS_URL.format(y=y, m=m), timeout=300)
            r.raise_for_status()
            open(p, "wb").write(r.content)
    for st in STATIONS.values():
        p = f"{root}/noaa/{st}.csv"
        if not os.path.exists(p):
            r = s.get(NOAA_URL.format(st=st), timeout=300)
            r.raise_for_status()
            open(p, "wb").write(r.content)


def flights(root: str = "data") -> pd.DataFrame:
    fs = sorted(glob.glob(f"{root}/bts/bts_*.csv.gz"))
    df = pd.concat(pd.read_csv(f, usecols=COLS, dtype={"FL_DATE": str}) for f in fs)
    df["FL_DATE"] = pd.to_datetime(df.FL_DATE.str[:10])
    return df


def snowfall(code: str, root: str = "data") -> pd.Series:
    """Daily snowfall at an airport, inches (NOAA reports millimetres)."""
    st = STATIONS[code]
    w = pd.read_csv(f"{root}/noaa/{st}.csv", usecols=["DATE", "SNOW"], parse_dates=["DATE"])
    return (w.set_index("DATE").SNOW / 25.4).rename(code)


if __name__ == "__main__":
    download()
    print("ok")
