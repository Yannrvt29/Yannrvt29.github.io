import base64
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

from build import buyer_margin, summary


class ValuationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = (Path(__file__).parent / "data.js").read_text(encoding="utf-8")
        cls.data = json.loads(
            text.removeprefix("window.SOLAR = ").strip().removesuffix(";")
        )
        dtype = [("price", "<i4"), ("south", "<u2"), ("east_west", "<u2")]
        cls.hours = np.frombuffer(base64.b64decode(cls.data["hourly"]), dtype=dtype)

    def test_capture_weights_output_and_includes_negative_prices(self):
        r = summary(np.array([-10.0, 100.0]), np.array([0.3, 0.1]))
        self.assertEqual(r["capture"], 17.5)
        self.assertEqual(r["negative_mwh"], 3.0)
        self.assertEqual(r["spot"], 70.0)
        self.assertIsNone(summary(np.array([50.0]), np.array([0.0]))["capture"])

    def test_break_even_and_variable_cost(self):
        r = summary(np.array([100.0, 20.0]), np.array([0.1, 0.3]))
        self.assertEqual(r["capture"], 40.0)
        self.assertEqual(buyer_margin(r["spot"], r["mwh"], 36.0, 4.0), 0)
        self.assertEqual(buyer_margin(r["spot"], r["mwh"], 41.0, 4.0), -20)

    def test_chronological_hours_and_dst(self):
        days = self.data["days"]
        self.assertEqual(len(self.hours), 43824)
        self.assertEqual(days["2023-03-26"][1], 23)
        self.assertEqual(days["2023-10-29"][1], 25)
        end = 0
        for start, count in days.values():
            self.assertEqual(start, end)
            end += count
        self.assertEqual(end, len(self.hours))

    def test_quarter_ledgers_reconcile_to_browser_hours(self):
        idx = pd.date_range(
            pd.Timestamp(self.data["epoch"], unit="s", tz="UTC"),
            periods=len(self.hours),
            freq="h",
        ).tz_convert("Europe/Zurich")
        for period, row in self.data["quarters"].items():
            mask = (idx.year == int(period[:4])) & (idx.quarter == int(period[-1]))
            dataset = self.hours[mask]
            p = dataset["price"] / 100
            self.assertAlmostEqual(row["baseload"], p.mean())
            for layout in ("south", "east_west"):
                energy = dataset[layout] / 10000 * 10
                self.assertAlmostEqual(row[layout]["spot"], p @ energy, places=5)
                self.assertAlmostEqual(row[layout]["mwh"], energy.sum())
                self.assertAlmostEqual(row[layout]["negative_mwh"], energy[p < 0].sum())

    def test_offer_uses_only_three_previous_matching_quarters(self):
        quarters = self.data["quarters"]
        for period, r in quarters.items():
            year = int(period[:4])
            for layout in ("south", "east_west"):
                pred = r[layout]["trailing_capture"]
                if year < 2022:
                    self.assertIsNone(pred)
                else:
                    history = [
                        quarters[str(year - n) + period[4:]][layout] for n in (1, 2, 3)
                    ]
                    self.assertAlmostEqual(
                        pred,
                        sum(t["spot"] for t in history)
                        / sum(t["mwh"] for t in history),
                    )

    def test_all_twenty_published_reference_values_are_mapped(self):
        rows = pd.read_csv(Path(__file__).parent / "reference.csv")
        self.assertEqual(len(self.data["quarters"]), 20)
        for period, r in self.data["quarters"].items():
            value = rows[
                (rows.year == int(period[:4])) & (rows.quarter == int(period[-1]))
            ].pv_chf_mwh.item()
            self.assertEqual(r["reference"], value)


if __name__ == "__main__":
    unittest.main()
