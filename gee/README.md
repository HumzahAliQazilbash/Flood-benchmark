# Earth Engine scripts

Paste any script into the [Earth Engine Code Editor](https://code.earthengine.google.com/) and press Run. Each one exports a CSV to Google Drive (Tasks tab) and draws its layers on the map.

| Script | What it does | Feeds |
|---|---|---|
| `jrc_buffer_median.js` | Median depth of flooded land within 200 m of each site, river removed, 7 return periods | Final JRC run (`jrcbuf_rp*` in `inputs/sites.csv`) and the benchmark |
| `jrc_point.js` | JRC depth at the site point, 7 return periods | JRC point run (`jrc_rp*`) |
| `aqueduct_point.js` | WRI Aqueduct riverine depth at the site point, baseline climate | Aqueduct run (`aqueduct_rp*`) |
| `sentinel1_change.js` | Share of a 250 m circle whose radar backscatter changed by more than 3 dB after the flood; Y/N/unclear score | Radar column of the benchmark |
| `sentinel2_before_after.js` | Cloud-free before and after true-colour images of every site, for scoring by eye | Optical column of the benchmark |
| `jrc_buffer_check.js` | Earlier test of 100 m vs 200 m buffers (max depth, flooded share) | Chose 200 m; not used in the model |

Final-analysis choices: JRC buffer depths for Rasuwagadhi and Upper Trishuli-1 were set back to point depths after review (see the main README). Every wet Aqueduct cell counts as water at the site.

**Note on the point, Aqueduct and Sentinel scripts:** these were rewritten for the repo from the method and the exported CSVs, because the scripts first run in the Code Editor weren't saved. Datasets, bands, radii, thresholds and image windows match the analysis. The Sentinel-1 before/after windows are the weeks either side of 26 August 2026. Re-running them should reproduce the earlier CSVs (`nepal_jrc_riverine.csv`, `nepal_aqueduct_riverine_key.csv`, `nepal_s1_change.csv`); small differences in the radar shares are possible if the exact windows differed.
