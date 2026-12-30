# Nepal flood loss model in Oasis LMF

A small catastrophe loss model for the 15 sites in the Nepal flood benchmark, built for open-source Oasis Loss Modelling Framework. This model currently follows the structure of PiWind (an Oasis example model) but uses flood depth instead of wind speed.

The prupose of this exercise is to understand **what would a standard catastrophe model, built on open source global flood maps, have expected these plants to lose?**

## How to run:

Use Python 3.10 or newer.

```javascript
pip install oasislmf
python build_model.py          # reads inputs/ through the lookup, writes exposure, keys, model data and settings
bash run.sh                    # runs Oasis twice: JRC hazard, then Aqueduct hazard
```

The results go to `runs/jrc/output/` and `runs/aqueduct/output/`.

## Adding a new asset

All site data lives in three files in `inputs/`:

| File                       | What it holds                                                                                           |
| -------------------------- | ------------------------------------------------------------------------------------------------------- |
| `inputs/sites.csv`         | One row per site: name, asset type, capacity, coordinates, published cost (if any) and flood depths     |
| `inputs/asset_types.csv`   | One row per asset type: its OED occupancy and construction codes, damage curve and fallback cost per MW |
| `inputs/damage_curves.csv` | Damage ratio against depth for each curve                                                               |

To add an asset:

1. **Add a row to inputs/sites.csv.** Fill in `name`, `asset_type` (`hydro` or `solar`), `capacity_mw`, `latitude` and `longitude`.
2. **Add its value, if published.** Put the cost in `published_cost`, set `cost_currency` to `USD` or `NPR`, and add the `cost_source`. If you leave these blank, the value is estimated from capacity.
3. **Give it flood depths, in one of two ways.**
   - Type the depths into the `jrc_rp*` and `aqueduct_rp*` columns, for example from your Earth Engine scripts.
   - Or leave them blank and save the hazard maps as GeoTIFFs, named like `hazard_maps/jrc/rp100.tif`. The lookup then reads the depth at the site's coordinates. This needs `pip install rasterio`.
4. **Mark channel cells if needed.** If a hazard map's wet cell is only the river channel, not the asset, put `jrc`, `aqueduct` or `jrc;aqueduct` in `channel_only`.
5. **Run it.** Run `python build_model.py`, then `bash run.sh`.

The lookup checks each row as it reads it. It stops with a clear message if a site has an unknown asset type, no depths, coordinates out of range or a duplicate name.

To add a new type of asset, such as wind, add a row to `asset_types.csv` and its curve to `damage_curves.csv`.

## The four parts of the model

Every Oasis model has the same four parts. Each part below lists its file or files and what it does.

### 1. Exposure: what is at risk

**File:** `exposure/location.csv`

This is an OED (Open Exposure Data) location file with one row per site: its coordinates, the perils it covers (`ORF:` riverine flood) and its value (`BuildingTIV`).

**Values:** seven sites use published project costs (Upper Trishuli-1, Upper Trishuli-3A, Super Trishuli, Rasuwagadhi, Upper Trishuli-3B and both solar parcels). The rest use capacity × USD 1.87m per MW, the average of the five published hydro costs. The total is about USD 1.50bn. `exposure/value_sources.csv` lists each value and where it came from.

**Assumptions:** these are construction costs at the time they were reported, not inflation-adjusted replacement costs, and all rupee figures are converted at NPR 135 per USD. Rasuwa Bhotekoshi is left out because it has no confirmed coordinates.

### 2. Keys: linking each asset to the model

**File:** `exposure/keys.csv`

For each location, this file says which hazard cell (`AreaPerilID`) and which damage curve (`VulnerabilityID`) to use. Each site is its own hazard cell. Hydro uses curve 1 and solar uses curve 2.

`lookup.py` generates this file, as the lookup in a commercial model would. For each site it:

- picks the damage curve from the asset type;
- sets the value from the published cost, or from capacity × cost per MW;
- reads the flood depths from `sites.csv` or from the hazard rasters.

### 3. Hazard: how deep the water gets

**Folder:** `model_data_jrc/` and `model_data_aqueduct/`

- **intensity\_bin\_dict.csv.** Oasis never sees metres, only bin numbers. Bin 1 is dry. The other bins cover 0–0.25 m, 0.25–0.5 m, and so on, up to more than 6 m.
- **event\_dict.csv and events\_p.csv.** These hold seven events, at the 1-in-10, 20, 50, 100, 200, 500 and 1,000 year floods. Each event stands for a band of return periods, ie. the 1-in-10 event happens at a rate of 1/10 − 1/20 = 0.05 a year.
- **footprint.csv.** This file gives the depth bin at every site for every event. Depths come from the depths you pulled from the JRC maps (1-in-10, 100, 500) and the Aqueduct maps (1-in-10, 100, 1,000). Between those return periods they are interpolated on a log scale.
- **occurrence\_lt.csv.** This places the events on a 10,000-year timeline at their annual rates, so Oasis can build exceedance probability curves.

**Assumptions:**

- Every flood event modelled hits all 15 sites at specified return period, would overestimate the loss damage in flood years (1-in-100, 1-in-500 etc.). Important for insurers, how much cost in a particular flood event.
- There is no uncertainty in the depth predicted by WRI and JRC models.
- In JRC, cells that are only the river channel are set to dry: Langtang Khola (about 18 m of water even at 1-in-10) and Upper Trishuli-1 (a flat 1 m at every return period). Aqueduct's 1 km cells are too coarse to separate river from floodplain, so every wet Aqueduct cell counts as flooding the site.

### 4. Vulnerability: how much damage that depth does

**Files:** `vulnerability.csv` and `damage_bin_dict.csv`

For each damage curve and depth bin, these files give the probability of each damage ratio (0%, 0–5%, 5–15%, … 95–100%). The mean damage comes from the JRC global depth-damage curve for industrial assets in Asia (Huizinga et al. 2017). It is spread with a beta distribution, so the model carries damage uncertainty.

**Assumption:** hydro and solar use the same curve for now. Better curves for each asset type would be the first improvement to make.

### 5. Financial terms: who pays for the damage

**Files:** `exposure/location.csv` (deductible) and `exposure/account.csv` (lender share)

The four parts above give the **ground-up loss**: the total physical damage. The Oasis financial module (FM) then applies financial terms to give the loss to one party, in this case a lender. These terms are illustrative, not taken from any real deal:

- **Deductible: 5% of each plant's value.** The owner absorbs the first 5% of value lost at each plant. It is written as an amount (`LocDed1Building`, `LocDedType1Building = 0`) so its meaning is unambiguous.
- **Lender share: 30%.** The lender bears 30% of whatever is left, applied as one policy layer from zero up to the whole portfolio value (`LayerParticipation = 0.3`).

So for each plant in each event: **lender loss = 30% × max(0, ground-up loss − 5% of value)**. For example, Rasuwagadhi is valued at about USD 137m, so its deductible is about USD 6.8m. A USD 100m ground-up loss there gives a lender loss of 30% × (100 − 6.8) ≈ USD 28m.

### Settings

**File:** `analysis_settings.json`

This file tells Oasis what to output:

- ground-up loss (`gul_` files) and lender loss after the financial terms (`il_` files), for the whole portfolio and by site;
- the event loss table;
- average annual loss;
- exceedance probability curves.

## Results

Ground-up loss, full uncertainty:

|                              | JRC hazard                                              | Aqueduct hazard                                                   |
| ---------------------------- | ------------------------------------------------------- | ----------------------------------------------------------------- |
| Average annual loss          | USD 16.5m (1.1% of value)                               | USD 5.1m (0.3%)                                                   |
| 1-in-100 year loss (OEP)     | USD 199m                                                | USD 72m                                                           |
| 1-in-500 year loss (OEP)     | USD 226m                                                | USD 95m                                                           |
| Sites with any modelled loss | Rasuwagadhi, Mailung Khola, Upper Trishuli-3A, Devighat | Chilime, Langtang Khola, Upper Trishuli-3B, Middle Trishuli Ganga |

JRC with a 200 m buffer (`jrcbuf`): instead of the depth at the single point, each site takes the median depth of the flooded land cells within 200 m, with the river channel removed (`gee/jrc_buffer_median.js`, results in `inputs/hazard_extracts/`). All the Earth Engine scripts behind the analysis, including the point depths, Aqueduct and the Sentinel-1 and Sentinel-2 checks, are listed in [`gee/README.md`](gee/README.md). It uses all seven JRC return periods (10, 20, 50, 75, 100, 200, 500).

Two sites are set back to their point depths after review: **Upper Trishuli-1** (its only flooded cell sat at the edge of the circle, unlikely to reach the plant; the point is river channel, so it stays dry) and **Rasuwagadhi** (its 10.6 m buffer median is river the permanent-water layer missed).

| Ground-up loss               | JRC point | Aqueduct | JRC 200 m buffer |
| ---------------------------- | --------- | -------- | ---------------- |
| Average annual loss          | USD 16.5m | USD 5.1m | USD 27.0m        |
| 1-in-100 year loss (OEP)     | USD 199m  | USD 72m  | USD 317m         |
| 1-in-1,000 year loss (OEP)   | USD 235m  | USD 100m | USD 363m         |
| Lender average annual loss   | USD 4.5m  | USD 1.3m | USD 7.4m         |
| Lender 1-in-100 year loss    | USD 55m   | USD 19m  | USD 88m          |

The buffer run floods 9 of the 10 damaged sites and none of the 5 undamaged ones. Some hits still rest on few cells: Chilime on one, and solar parcel B on the same two cells as Devighat, 130 m away.

Lender loss (30% share after a 5% deductible), full uncertainty. The lender's exposure is 30% of USD 1.50bn, about USD 449m:

|                            | JRC hazard                         | Aqueduct hazard |
| -------------------------- | ---------------------------------- | --------------- |
| Average annual loss        | USD 4.5m (1.0% of lender exposure) | USD 1.3m (0.3%) |
| 1-in-100 year loss (OEP)   | USD 55m                            | USD 19m         |
| 1-in-500 year loss (OEP)   | USD 63m                            | USD 26m         |
| 1-in-1,000 year loss (OEP) | USD 66m                            | USD 27m         |

**What this shows:**

- **The deductible matters most for small, frequent losses.** Before the 30% share, the deductible cuts JRC's average annual loss by about 9% and Aqueduct's by about 16%. Aqueduct's shallower depths give smaller losses, and more of each one falls under the deductible.
- **The choice of flood map changes the answer about threefold.** It also changes which sites carry the loss, which matches the benchmark: the two maps flag different plants, with no overlap.
- **Most of the real damage sits where the model shows no loss.** Trishuli (reported NPR 6.75bn), Upper Trishuli-1 and the solar plant are zero in both runs, because neither map floods them.
- **Where the hazard was right, the damage curve did reasonably well.** Devighat's modelled 1-in-100 year loss is about USD 21m, against reported damage of NPR 4.5bn, roughly USD 34m. Its value is still an estimate from capacity, so a published cost would tighten this.

## Ways to improve it

1. Real replacement values, from project costs.
2. Asset-specific damage curves for hydropower headworks, powerhouses and solar arrays.
3. Partial correlation between sites instead of full correlation.
4. A debris-flow or GLOF hazard layer, which is the hazard that actually caused the loss.
5. Real financial terms: each plant's actual debt share, and any insurance cover with its deductible and limit, in place of the illustrative 5% deductible and 30% share. Business interruption (lost revenue while a plant is offline) could be added as `BITIV`, which for hydropower is often the larger loss.
6. **To do:** run the model with mean damage only (no damage uncertainty) as well as with full uncertainty, and compare the results. Expected annual loss should barely change, but the bad-year losses (1-in-100 and above) should come out lower without the uncertainty. The 15% spread is itself an assumption, so this shows how much the results depend on it.
