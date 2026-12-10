# Data folder

## `chirps_monthly.csv` – monthly rainfall

Columns:

```
district,year,month,rainfall_mm
```

One row per district per month: 2,196 rows covering 4 districts × 549 months
(January 1981 to September 2026). `rainfall_mm` is the total rainfall for that month.

### Where the values come from

- **Dataset:** CHIRPS v2.0 daily rainfall (Climate Hazards Center, UC Santa Barbara).
- **Retrieved from:** the ClimateSERV API (NASA/USAID SERVIR),
  `climateserv.servirglobal.net`, on 10 December 2026.
- **Area:** for each district, the average over a 0.05° × 0.05° box (one CHIRPS grid
  cell) centred on the district town:

  | District | Latitude | Longitude |
  |---|---|---|
  | Gulu | 2.78 | 32.30 |
  | Lira | 2.25 | 32.90 |
  | Mbale | 1.08 | 34.18 |
  | Masaka | -0.33 | 31.73 |

- **Processing:** the daily values were summed into calendar months. A month is kept
  only when every day in it has a valid value, so no month is under-counted.

A point (one grid cell) stands for the whole district. Averaging every cell inside
the district boundary (zonal statistics in QGIS) would be more representative.

## `unma_outlook.txt` – seasonal outlook

Format (lines starting with `#` are comments):

```
season: Sep-Dec 2026
Gulu: above normal
```

The `season:` line says which months the outlook covers. Each other line gives one
district's category: `above normal`, `normal` or `below normal`. The dashboard uses
the outlook only for a season that starts inside those months. For any other season
it uses the long-term average, because no outlook has been issued for it yet.

### Current values: September–December 2026

The national September–December 2026 outlook was released at the end of August 2026
by the Ministry of Water and Environment, which oversees UNMA. It forecast
near-normal to above-normal rainfall for most of the country. Per district:

| District | Category | Basis |
|---|---|---|
| Masaka | above normal | Named among the central districts expected to get above-normal rain [1] |
| Mbale | above normal | Mount Elgon region forecast above normal [1], [2] |
| Gulu | above normal | "West Nile and other parts of northern Uganda" forecast above normal [1] (regional, not named) |
| Lira | above normal | Same northern Uganda statement [1]; one report calls northern Uganda near normal to above normal [2] (regional, not named) |

Gulu and Lira are inferred from regional statements, so check them against the
official UNMA bulletin (https://www.unma.go.ug) before relying on them.

[1] Uganda Radio Network, "Uganda forecasts above-normal rains, warmer temperatures
through December," 1 Sep 2026. https://ugandaradionetwork.com/s/uganda-forecasts-above-normal-rains-warmer-temperatures-through-december/

[2] Uganda Online (Daily Monitor), "El Niño to bring above-normal rains across Uganda,
varied regional impacts expected," 31 Aug 2026. https://ugandaonline.net/news/2026-08-31--el-ni-o-to-bring-above-normal-rains-across-uganda-varied-regional-impacts-expected--a305eb0d110c/
