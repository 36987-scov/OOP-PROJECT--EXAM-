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

## `unma_outlook.txt` – seasonal outlook (still to add)

One line containing this season's UNMA outlook for the district's region:
`above normal`, `normal` or `below normal`. Take it from the latest UNMA seasonal
rainfall outlook.
