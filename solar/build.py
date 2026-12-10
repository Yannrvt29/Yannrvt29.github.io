"""Reproduce the Swiss pay-as-produced valuation and its hourly browser dataset."""

import base64
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "local/cache"
ZONE = "Europe/Zurich"
CAPACITY = 10.0  # MWp
PANELS = {"south": (0, 30), "east": (-90, 20), "west": (90, 20)}


def retrieve(name, url):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if not path.exists():
        for attempt in range(4):
            try:
                with urlopen(url, timeout=90) as response:
                    data = response.read()
                tmp = path.with_suffix(".part")
                tmp.write_bytes(data)
                os.replace(tmp, path)
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
    return json.loads(path.read_bytes())


def load_inputs():
    dates = pd.date_range(
        "2019-01-01", "2024-01-01", inclusive="left", freq="h", tz=ZONE
    )
    price_parts = []
    for year in range(2019, 2024):
        url = f"https://api.energy-charts.info/price?bzn=CH&start={year}-01-01&end={year}-12-31"
        raw = retrieve(f"price-{year}.json", url)
        if raw["unit"] != "EUR / MWh":
            raise ValueError("Unexpected power-price unit")
        price_parts.append(
            pd.Series(
                raw["price"],
                index=pd.to_datetime(raw["unix_seconds"], unit="s", utc=True),
            )
        )
    prices = pd.concat(price_parts).reindex(dates)
    rates = retrieve(
        "fx.json",
        "https://api.frankfurter.dev/v1/2017-12-20..2023-12-31?base=EUR&symbols=CHF",
    )
    if rates["base"] != "EUR":
        raise ValueError("Unexpected FX base")
    fx = pd.Series(
        {pd.Timestamp(d): v["CHF"] for d, v in rates["rates"].items()}
    ).sort_index()
    prior_dates = dates.tz_localize(None).normalize() - pd.Timedelta(days=1)
    chf = fx.reindex(prior_dates, method="ffill").to_numpy()
    profiles = {}
    for name, (aspect, angle) in PANELS.items():
        params = dict(
            lat=46.23,
            lon=7.36,
            startyear=2018,
            endyear=2023,
            raddatabase="PVGIS-SARAH3",
            pvcalculation=1,
            peakpower=1,
            loss=14,
            angle=angle,
            aspect=aspect,
            outputformat="json",
        )
        hours = retrieve(
            name + ".json",
            "https://re.jrc.ec.europa.eu/api/v5_3/seriescalc?" + urlencode(params),
        )["outputs"]["hourly"]
        utc = pd.to_datetime(
            [h["time"] for h in hours], format="%Y%m%d:%H%M", utc=True
        ).floor("h")
        # PVGIS supplies W for a 1 kWp array. Divide by 1000 for MW per MWp.
        profiles[name] = pd.Series([h["P"] / 1000 for h in hours], index=utc).reindex(
            dates
        )
    frame = pd.DataFrame(
        {
            "price": prices.to_numpy() * chf,
            "south": profiles["south"],
            "east_west": (profiles["east"] + profiles["west"]) / 2,
        },
        index=dates,
    )
    if (
        not np.isfinite(frame.to_numpy()).all()
        or (frame[["south", "east_west"]] < 0).any().any()
    ):
        raise ValueError("Incomplete price, FX or generation inputs")
    return frame.round({"price": 2, "south": 4, "east_west": 4})


def summary(price, profile):
    mwh = np.asarray(profile) * CAPACITY
    revenue = float(np.dot(price, mwh))
    energy = float(mwh.sum())
    return {
        "mwh": energy,
        "spot": revenue,
        "capture": revenue / energy if energy else None,
        "negative_mwh": float(mwh[np.asarray(price) < 0].sum()),
    }


def buyer_margin(spot, mwh, strike, cost):
    return spot - mwh * (strike + cost)


def build(frame):
    ref = pd.read_csv(HERE / "reference.csv").set_index(["year", "quarter"]).pv_chf_mwh
    groups = {}
    rows = []
    for (year, q), part in frame.groupby([frame.index.year, frame.index.quarter]):
        key = f"{year}-Q{q}"
        record = {
            "baseload": float(part.price.mean()),
            "reference": float(ref.at[year, q]),
        }
        for name in ("south", "east_west"):
            s = summary(part.price, part[name])
            prior = [groups.get(f"{year-n}-Q{q}", {}).get(name) for n in (1, 2, 3)]
            s["trailing_capture"] = (
                (sum(a["spot"] for a in prior) / sum(a["mwh"] for a in prior))
                if all(prior)
                else None
            )
            record[name] = s
            rows.append(
                dict(
                    period=key,
                    layout=name,
                    baseload=record["baseload"],
                    national_pv=record["reference"],
                    **s,
                )
            )
        groups[key] = record
    day_groups = frame.groupby(frame.index.strftime("%Y-%m-%d")).indices
    days = {key: [int(ids[0]), len(ids)] for key, ids in day_groups.items()}
    dtype = [("price", "<i4"), ("south", "<u2"), ("east_west", "<u2")]
    hourly = np.empty(len(frame), dtype=dtype)
    for name, scale in [("price", 100), ("south", 10000), ("east_west", 10000)]:
        hourly[name] = np.rint(frame[name].to_numpy() * scale).astype(
            hourly.dtype[name]
        )
    data = dict(
        epoch=int(frame.index[0].timestamp()),
        capacity=CAPACITY,
        quarters=groups,
        days=days,
        hourly=base64.b64encode(hourly.tobytes()).decode(),
    )
    (HERE / "data.js").write_text(
        "window.SOLAR = "
        + json.dumps(data, separators=(",", ":"), allow_nan=False)
        + ";\n",
        encoding="utf-8",
        newline="\n",
    )
    pd.DataFrame(rows).to_csv(
        HERE / "quarters.csv", index=False, float_format="%.8f", lineterminator="\n"
    )
    return groups


if __name__ == "__main__":
    frame = load_inputs()
    groups = build(frame)
    print(f"{len(frame):,} complete delivery hours and {len(groups)} Swiss quarters")
    print(json.dumps(groups["2023-Q2"], indent=2))
