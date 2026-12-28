# Intensity bins: how flood depth becomes damage

Oasis never sees metres. It only sees bin numbers. Each flood depth is placed into a depth band called an intensity bin, and the damage curve gives one damage distribution per bin. The bins are set in `build_model.py` as `DEPTH_EDGES`. Each run writes a copy to `model_data_<hazard>/intensity_bin_dict.csv`.

![Damage curve with the model's depth bins](intensity_bins.png)

## The 10 bins

| Bin | Depth range | Depth used for damage | Mean damage |
|---|---|---|---|
| 1 | under 1 cm (dry) | 0 | 0% |
| 2 | 1 cm–0.25 m | 0.13 m | about 7% |
| 3 | 0.25–0.5 m | 0.375 m | about 21% |
| 4 | 0.5–1.0 m | 0.75 m | about 38% |
| 5 | 1.0–1.5 m | 1.25 m | about 56% |
| 6 | 1.5–2.0 m | 1.75 m | about 68% |
| 7 | 2–3 m | 2.5 m | about 79% |
| 8 | 3–4 m | 3.5 m | about 89% |
| 9 | 4–6 m | 5 m | about 96% |
| 10 | over 6 m | 7 m | about 99% |

## How a depth becomes a damage figure

1. **Depth.** Each site's flood depth in an event is interpolated from the hazard map's return periods.
2. **Bin.** The depth is placed in its bin. For example, 2.3 m goes in bin 7.
3. **Mean damage.** The damage curve is read at the bin's midpoint depth. Bin 10 has no upper limit, so it uses 7 m.
4. **Uncertainty.** The mean is spread across 12 damage bands (0%, 0–5%, 5–15% … 95–100%) using a beta distribution with a 15% coefficient of variation. This gives a range of outcomes rather than one fixed number, and it is written to `vulnerability.csv`.

## Why these widths

The bins are narrow, at 0.25 to 0.5 m, up to 2 m, because that's where the damage curve climbs fastest: from 0% to about 70%. A small change in depth there means a large change in damage. Beyond 2 m the curve flattens and the asset is mostly destroyed, so wider bins lose little.

## Limitations

- **Every depth in a bin gets the same damage.** A site at 2.1 m and one at 2.9 m are treated as identical. The error is largest in the wide bins (2–3 m, 4–6 m), as the gap between the curve and the orange steps in the chart shows.
- **The bins are a judgement call.** They aren't taken from a standard, and different bins would shift the results slightly. A sensitivity test with finer bins, such as 0.25 m steps up to 4 m, would show how much they matter.
- **The bins assume clean water.** They measure water depth only. In the August 2026 event, debris and sediment did far more damage than water of the same depth would. The depth-damage approach doesn't capture this at all.
