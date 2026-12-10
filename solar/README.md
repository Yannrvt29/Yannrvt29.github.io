# Solar PPA desk

[Open the desk](https://yannrvt29.github.io/solar/) · [Quarterly results](quarters.csv) · [Data builder](build.py)

Value a fixed-price, pay-as-produced contract for a hypothetical 10 MWp photovoltaic plant near Sion, Switzerland (46.23° N, 7.36° E). The buyer pays an agreed CHF/MWh strike for every MWh generated and sells it at the Swiss day-ahead price. Compare two fixed PV layouts at the same installed capacity and select any Swiss delivery day from 2019 through 2023.

## Worked example

| Q2 2023 | South, 30° tilt | Equal east/west, 20° tilt |
| --- | ---: | ---: |
| Generated MWh | 4,258.7 | 3,994.6 |
| Capture price in CHF/MWh | 80.51 | 81.23 |
| Spot sales in CHF | 342,878 | 324,500 |
| Break-even strike with CHF 4/MWh variable cost | 76.51 | 77.23 |

The market averaged CHF 95.96/MWh over all delivery hours. The official Swiss PV reference was CHF 76.92/MWh. East/west generation captured a higher price per MWh but produced less energy. The two configurations differ in both azimuth and tilt.

## How valuation works

For hourly generation (G) in MWh, spot price (P) in CHF/MWh, contract strike (K), and variable cost (C)

- Spot sales equal the sum of hourly generation times its matching price.
- The capture price is spot sales divided by total generation. Negative spot prices count in full.
- The producer receives total generation times the strike. The buyer's margin is spot sales less the producer payment and variable costs.
- The realized break-even strike is capture price less variable cost. The daily chart displays power averaged or approximated over one-hour bins. For these bins 1 MW corresponds to 1 MWh.
- The optional trailing offer uses production-weighted spot proceeds from the same quarter in the prior three years, then subtracts the chosen cost. It is available for 2022 and 2023. It uses no delivery-quarter results. It is a historical quoting rule with no forward-curve estimate, risk premium or financing allowance.

Valuations omit curtailment, grid limits, certificate revenue, taxes, financing and actual balancing costs. The cost input is a scenario assumption. Spot proceeds assume the produced volume can realize the day-ahead price. Volume errors, executable prices and hedging would matter on a real desk.

## Inputs

- **Production.** JRC PVGIS 5.3, satellite database SARAH3, crystalline-silicon fixed arrays using the API defaults and 14% system losses. The south plant uses 30° tilt, azimuth 0°. East/west combines equal capacities at −90° and +90°, each tilted 20°. PVGIS returns modeled W for 1 kWp, sampled at the satellite timestamp. We use its containing UTC hour and treat the sample as representative of that hour's generation. This is a modeled plant profile. [PVGIS API](https://joint-research-centre.ec.europa.eu/photovoltaic-geographical-information-system-pvgis/using-pvgis-5/api-non-interactive-service_en)
- **Power prices.** Swiss hourly day-ahead spot prices in EUR/MWh from Fraunhofer ISE Energy-Charts. The response credits Bundesnetzagentur / SMARD.de under CC BY 4.0. Project transformations include currency conversion, hourly alignment and aggregation. [Energy-Charts API](https://api.energy-charts.info/) · [SMARD](https://www.smard.de/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Currency.** CHF per EUR from the ECB reference-rate series via Frankfurter v1. We apply the last fixing dated strictly before the local delivery day. Weekends and holidays carry forward the previous fixing. [Frankfurter](https://frankfurter.dev/) · [ECB reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)
- **National benchmark.** The Swiss Federal Office of Energy publishes a national solar price weighted by measured quarter-hour PV injections. The comparison uses the PV table in the July 2023 report through Q2 2023 and the official quarterly CSV thereafter. Site, orientation, time resolution and conversion conventions can cause differences. [OFEN historical table](https://pubdb.bfe.admin.ch/fr/publication/download/9319) · [OFEN quarterly CSV](https://www.bfe-ogd.ch/ogd60_rmp_quartalspreise.csv)

All joins are made in physical time; days and quarters are grouped in Europe/Zurich. The 43,824 hours include Swiss local 23- and 25-hour days. Price is rounded to CHF 0.01/MWh and output per MWp to four decimals before all calculations. The same quantized observations drive the browser and CSV.

## Rebuild

With Python 3.12, from the repository root

```shell
python -m pip install -r solar/requirements.txt
python solar/build.py
python -m unittest discover -s solar -p "test_*.py" -v
```

The build retrieves public source files into the ignored `local/cache/` directory, then recreates `solar/data.js` and `solar/quarters.csv`. The shipped site works offline with no API calls.
