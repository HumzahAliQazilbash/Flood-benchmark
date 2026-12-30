"""
Lookup: turns the site list in inputs/sites.csv into what the Oasis model needs.

For each site it works out
  1. the damage curve        from its asset_type, via inputs/asset_types.csv
  2. the value at risk       from its published cost, or capacity x a cost per MW
  3. the flood depths        for each hazard map (JRC, Aqueduct) at each return period

Depths come from the site's depth columns if they are filled in. If they are blank, the lookup
reads them from hazard rasters at the site's coordinates, if you have saved the rasters as
    hazard_maps/<hazard>/rp<N>.tif      e.g. hazard_maps/jrc/rp100.tif
(GeoTIFFs in WGS84, depth in metres, exported from Earth Engine). Reading rasters needs rasterio:
    pip install rasterio

To add an asset: add a row to inputs/sites.csv, then run build_model.py and run.sh.
"""
import os
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = os.path.join(HERE, "inputs")
NPR_PER_USD = 135   # ASSUMPTION: one approximate exchange rate for all rupee figures

# Hazard maps used, and the return periods to read for each. Every <hazard>_rp<N> column in
# inputs/sites.csv is picked up automatically, so adding a column (e.g. jrc_rp20) adds that return period.
HAZARDS = ["jrc", "aqueduct", "jrcbuf"]   # jrcbuf = JRC median flooded-land depth within 200 m


def hazard_rps(sites):
    rps = {}
    for h in HAZARDS:
        found = sorted(int(c.split("_rp")[1]) for c in sites.columns
                       if c.startswith(f"{h}_rp") and c.split("_rp")[1].isdigit())
        if not found:
            raise SystemExit(f"inputs/sites.csv has no {h}_rp<N> columns")
        rps[h] = found
    return rps


def load_sites():
    sites = pd.read_csv(os.path.join(INPUTS, "sites.csv"), dtype={"channel_only": str, "cost_currency": str})
    sites["channel_only"] = sites["channel_only"].fillna("")
    problems = []
    for _, s in sites.iterrows():
        if not (-90 <= s.latitude <= 90 and -180 <= s.longitude <= 180):
            problems.append(f"{s['name']}: latitude/longitude out of range")
        if pd.isna(s.capacity_mw) and pd.isna(s.published_cost):
            problems.append(f"{s['name']}: needs either capacity_mw or published_cost to set its value")
    if sites["name"].duplicated().any():
        problems.append("duplicate site names: " + ", ".join(sites.loc[sites["name"].duplicated(), "name"]))
    if problems:
        raise SystemExit("Problems in inputs/sites.csv:\n  " + "\n  ".join(problems))
    return sites


def load_asset_types():
    return pd.read_csv(os.path.join(INPUTS, "asset_types.csv")).set_index("asset_type")


def load_damage_curves():
    df = pd.read_csv(os.path.join(INPUTS, "damage_curves.csv")).sort_values(["vulnerability_id", "depth_m"])
    return {vid: (g.depth_m.tolist(), g.damage_ratio.tolist()) for vid, g in df.groupby("vulnerability_id")}


# ------------------------------------------------------------------ 1. damage curve
def vulnerability_for(site, asset_types):
    if site.asset_type not in asset_types.index:
        raise SystemExit(f"{site['name']}: asset_type '{site.asset_type}' is not in inputs/asset_types.csv. "
                         f"Known types: {', '.join(asset_types.index)}")
    t = asset_types.loc[site.asset_type]
    return int(t.vulnerability_id), int(t.occupancy_code), int(t.construction_code)


# ------------------------------------------------------------------ 2. value
def published_usd(site):
    if pd.isna(site.published_cost):
        return None
    cur = (site.cost_currency or "USD").upper()
    if cur == "USD":
        return float(site.published_cost)
    if cur == "NPR":
        return float(site.published_cost) / NPR_PER_USD
    raise SystemExit(f"{site['name']}: cost_currency must be USD or NPR, not '{cur}'")


def cost_per_mw(sites, asset_types):
    """Fallback USD per MW for each asset type. 'mean' = average of that type's published costs per MW."""
    rates = {}
    for atype, t in asset_types.iterrows():
        v = str(t.fallback_cost_per_mw_usd).strip()
        if v.lower() == "mean":
            pub = [published_usd(s) / s.capacity_mw for _, s in sites[sites.asset_type == atype].iterrows()
                   if published_usd(s) is not None and not pd.isna(s.capacity_mw)]
            if not pub:
                raise SystemExit(f"asset_type '{atype}' uses 'mean' but no {atype} site has a published cost")
            rates[atype] = sum(pub) / len(pub)
        else:
            rates[atype] = float(v)
    return rates


def value_for(site, rates):
    usd = published_usd(site)
    if usd is not None:
        return usd, site.cost_source if isinstance(site.cost_source, str) else "Published cost"
    rate = rates[site.asset_type]
    return site.capacity_mw * rate, f"Estimate: {site.capacity_mw} MW x USD {rate / 1e6:.2f}m per MW"


# ------------------------------------------------------------------ 3. flood depths
def _raster_depth(hazard, rp, lat, lon):
    path = os.path.join(HERE, "hazard_maps", hazard, f"rp{rp}.tif")
    if not os.path.exists(path):
        return None
    try:
        import rasterio
    except ImportError:
        raise SystemExit("Reading hazard rasters needs rasterio: pip install rasterio")
    with rasterio.open(path) as src:
        val = next(src.sample([(lon, lat)]))[0]
        nodata = src.nodata
    if nodata is not None and val == nodata:
        return 0.0
    return max(float(val), 0.0)


def depths_for(site, hazard, rps):
    """Depths (m) at the hazard map's return periods. Channel-only cells count as dry at the asset."""
    if hazard in site.channel_only.split(";"):
        return rps, [0.0] * len(rps)
    depths = []
    for rp in rps:
        v = site.get(f"{hazard}_rp{rp}")
        if pd.isna(v):
            v = _raster_depth(hazard, rp, site.latitude, site.longitude)
        if v is None:
            raise SystemExit(f"{site['name']}: no {hazard} depth for 1-in-{rp}. Fill in {hazard}_rp{rp} in "
                             f"inputs/sites.csv, or save the map as hazard_maps/{hazard}/rp{rp}.tif")
        depths.append(float(v))
    return rps, depths


# ------------------------------------------------------------------ everything for one run
def run_lookup():
    """Returns one dict per site with everything build_model.py needs, in sites.csv order."""
    sites, types = load_sites(), load_asset_types()
    rates = cost_per_mw(sites, types)
    rps = hazard_rps(sites)
    out = []
    for i, (_, s) in enumerate(sites.iterrows(), start=1):
        vid, occ, con = vulnerability_for(s, types)
        tiv, src = value_for(s, rates)
        out.append({"loc_id": i, "name": s["name"], "asset_type": s.asset_type, "latitude": s.latitude,
                    "longitude": s.longitude, "vulnerability_id": vid, "occupancy_code": occ,
                    "construction_code": con, "tiv": tiv, "value_source": src,
                    "depths": {h: depths_for(s, h, rps[h]) for h in HAZARDS}})
    return out, rates
