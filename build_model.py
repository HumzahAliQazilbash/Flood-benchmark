"""
Build a simple Oasis LMF flood model for the 2026 Nepal (Bhotekoshi-Trishuli) benchmark sites.

Run:  python build_model.py
It writes:
  exposure/location.csv          OED location file (the assets and their values)
  exposure/keys_jrc.csv          which hazard cell and damage curve each asset uses
  model_data_jrc/  model_data_aqueduct/   hazard footprints, events, occurrence, damage curves
  analysis_settings.json         which outputs Oasis should produce

Every number marked ASSUMPTION is a placeholder you should be able to defend or change.
"""
import json, math, os, random
import numpy as np
import pandas as pd
from scipy.stats import beta

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- 1. Exposure
# From the Nepal Flood Benchmark Assets sheet. Depths are flood depth in metres at the site point.
# Rasuwa Bhotekoshi is left out: it has no confirmed coordinates, so no hazard.
SITES = [
    # name, type, MW, lat, lon, aq10, aq100, aq1000, jrc10, jrc100, jrc500, reported damage NPR bn
    ("Rasuwagadhi", "hydro", 111.0, 28.2392, 85.3575, 0, 0, 0, 1.485, 2.28, 2.718, None),
    ("Chilime", "hydro", 22.1, 28.16603, 85.34075, 0.3853, 0.8659, 1.3378, 0, 0, 0, None),
    ("Langtang Khola", "hydro", 20.0, 28.16389, 85.34132, 0.3853, 0.8659, 1.3378, 18.14, 18.67, 18.966, 2.7),
    ("Mailung Khola", "hydro", 5.0, 28.0705, 85.2073, 0, 0, 0, 8.61, 9.219, 9.528, None),
    ("Upper Mailung", "hydro", 14.8, 28.0989, 85.1833, 0, 0, 0, 0, 0, 0, 0.0286),
    ("Upper Trishuli-3A", "hydro", 60.0, 28.0258, 85.1872, 0, 0, 0, 0.64, 1.02, 1.252, None),
    ("Trishuli", "hydro", 24.0, 27.9464, 85.1661, 0, 0, 0, 0, 0, 0, 6.75),
    ("Devighat", "hydro", 14.1, 27.8884, 85.1345, 0, 0, 0, 1.559, 2.509, 3.089, 4.536),
    ("Nuwakot solar parcel A", "solar", 12.5, 27.88076, 85.12425, 0, 0, 0, 0, 0, 0, 3.5),
    ("Nuwakot solar parcel B", "solar", 12.5, 27.88859, 85.13322, 0, 0, 0, 0, 0, 0, None),
    ("Upper Trishuli-1", "hydro", 216.0, 28.0737, 85.208, 0, 0, 0, 1.0, 1.0, 1.0, None),
    ("Upper Trishuli-3B", "hydro", 37.0, 27.996, 85.1836, 0.3853, 0.8659, 1.3378, 0, 0, 0, None),
    ("Sanjen Khola", "hydro", 78.0, 28.2442, 85.2861, 0, 0, 0, 0, 0, 0, None),
    ("Middle Trishuli Ganga", "hydro", 15.6, 27.963333, 85.175, 0.3853, 0.8659, 1.3378, 0, 0, 0, None),
    ("Super Trishuli (control)", "hydro", 100.0, 27.8683, 84.6424, 0, 0, 0, 0, 0, 0, 0.0),
]
# In the benchmark these cells were the river channel itself, not floodplain at the asset,
# so the model treats them as dry at the asset (same call as the report's "Channel" results).
CHANNEL_ONLY = {"jrc": {"Langtang Khola", "Upper Trishuli-1"}, "aqueduct": {"Chilime", "Langtang Khola"}}
# Asset values. Where a project cost has been published, use it; otherwise capacity x cost per MW.
# These are construction costs at the time they were reported, not inflation-adjusted replacement costs.
NPR_PER_USD = 135   # ASSUMPTION: one approximate exchange rate for all rupee figures
PUBLISHED_COST_USD = {
    # site: (USD, source)
    "Upper Trishuli-1": (647e6, "Korea JoongAng Daily: USD 647m project"),
    "Upper Trishuli-3A": (125.775e6, "MDWiki: USD 125.775m project cost"),
    "Super Trishuli (control)": (136.178e6, "Power Technology: about USD 136.178m"),
    "Rasuwagadhi": (18.47e9 / NPR_PER_USD, "Republica: cost rose to NPR 18.47bn"),
    "Upper Trishuli-3B": (8.22e9 / NPR_PER_USD, "Himalayan Times: NPR 8.22bn incl. interest"),
    "Nuwakot solar parcel A": (4e9 / 2 / NPR_PER_USD, "Dainiki: about NPR 4bn for 25 MW, split across 2 parcels"),
    "Nuwakot solar parcel B": (4e9 / 2 / NPR_PER_USD, "Dainiki: about NPR 4bn for 25 MW, split across 2 parcels"),
}
# Fallback for sites with no published cost: average (mean) USD per MW of the published hydro projects.
CAPACITY_MW = {"Upper Trishuli-1": 216, "Upper Trishuli-3A": 60, "Super Trishuli (control)": 100,
               "Rasuwagadhi": 111, "Upper Trishuli-3B": 37}
HYDRO_MEAN_PER_MW = sum(PUBLISHED_COST_USD[k][0] / mw for k, mw in CAPACITY_MW.items()) / len(CAPACITY_MW)
COST_PER_MW = {"hydro": HYDRO_MEAN_PER_MW, "solar": 1.2e6}   # ASSUMPTION (solar fallback unused)
VULN_ID = {"hydro": 1, "solar": 2}
PERIL = "ORF"                                     # OED code for riverine flood

# ---------------------------------------------------------------- 2. Hazard
# Intensity bins: Oasis never sees "metres", only bin numbers. Bin 1 = dry.
DEPTH_EDGES = [0.0, 0.01, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 99.0]   # metres
N_IBINS = len(DEPTH_EDGES) - 1

def depth_to_bin(d):
    for i in range(N_IBINS):
        if DEPTH_EDGES[i] <= d < DEPTH_EDGES[i + 1]:
            return i + 1
    return N_IBINS

# Events: one event per return period, every site at that return period at once.
# ASSUMPTION: full correlation across sites (one flood hits the whole valley at the same severity).
EVENT_RPS = [10, 20, 50, 100, 200, 500, 1000]

def depth_at_rp(rp, rps, depths):
    """Interpolate depth linearly in log(return period); hold flat beyond the last map."""
    if max(depths) == 0:
        return 0.0
    lr = [math.log(r) for r in rps]
    x = math.log(rp)
    if x <= lr[0]:
        return depths[0]
    if x >= lr[-1]:
        return depths[-1]
    return float(np.interp(x, lr, depths))

def event_rates():
    """Each event stands for a band of return periods: rate = 1/RP_i - 1/RP_next."""
    rates = []
    for i, rp in enumerate(EVENT_RPS):
        nxt = EVENT_RPS[i + 1] if i + 1 < len(EVENT_RPS) else None
        rates.append(1 / rp - (1 / nxt if nxt else 0))
    return rates

# ---------------------------------------------------------------- 3. Vulnerability
# Damage ratio vs depth. ASSUMPTION: JRC global depth-damage curve for industrial assets in Asia
# (Huizinga et al. 2017), used for both hydro and solar until better curves are found.
CURVE_DEPTH = [0, 0.5, 1, 1.5, 2, 3, 4, 5, 6]
CURVES = {
    1: [0, 0.28, 0.48, 0.63, 0.72, 0.86, 0.91, 0.96, 1.0],   # hydro
    2: [0, 0.28, 0.48, 0.63, 0.72, 0.86, 0.91, 0.96, 1.0],   # solar
}
UNCERTAINTY = 0.15   # ASSUMPTION: coefficient of variation of the damage ratio
DAMAGE_EDGES = [0, 0.0001, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0]

def mean_damage(vid, depth):
    return float(np.interp(depth, CURVE_DEPTH, CURVES[vid]))

def damage_distribution(mean):
    """Spread a mean damage ratio across damage bins with a beta distribution."""
    nb = len(DAMAGE_EDGES) - 1
    if mean <= 0:
        p = [0.0] * nb; p[0] = 1.0; return p
    mean = min(mean, 0.99)
    var = (UNCERTAINTY * mean) ** 2
    var = min(var, mean * (1 - mean) * 0.9)
    k = mean * (1 - mean) / var - 1
    a, b = mean * k, (1 - mean) * k
    p = [0.0] + [beta.cdf(DAMAGE_EDGES[i + 1], a, b) - beta.cdf(DAMAGE_EDGES[i], a, b) for i in range(1, nb)]
    s = sum(p)
    return [x / s for x in p]

# ---------------------------------------------------------------- write files
def write_model(name, rps_key):
    d = os.path.join(HERE, f"model_data_{name}")
    os.makedirs(d, exist_ok=True)
    rows = []
    for ev, rp in enumerate(EVENT_RPS, start=1):
        for i, s in enumerate(SITES, start=1):
            if rps_key == "jrc":
                depth = depth_at_rp(rp, [10, 100, 500], [s[8], s[9], s[10]])
            else:
                depth = depth_at_rp(rp, [10, 100, 1000], [s[5], s[6], s[7]])
            if s[0] in CHANNEL_ONLY[rps_key]:
                depth = 0.0
            rows.append((ev, i, depth_to_bin(depth), 1.0))   # ASSUMPTION: no hazard uncertainty
    pd.DataFrame(rows, columns=["event_id", "areaperil_id", "intensity_bin_id", "probability"]).to_csv(
        os.path.join(d, "footprint.csv"), index=False)

    vrows = []
    for vid in CURVES:
        for ib in range(1, N_IBINS + 1):
            lo, hi = DEPTH_EDGES[ib - 1], min(DEPTH_EDGES[ib], 8.0)
            mid = 0.0 if ib == 1 else (lo + hi) / 2
            for db, p in enumerate(damage_distribution(mean_damage(vid, mid)), start=1):
                if p > 1e-6:
                    vrows.append((vid, ib, db, round(p, 6)))
    pd.DataFrame(vrows, columns=["vulnerability_id", "intensity_bin_id", "damage_bin_id", "probability"]).to_csv(
        os.path.join(d, "vulnerability.csv"), index=False)

    nb = len(DAMAGE_EDGES) - 1
    pd.DataFrame({"bin_index": range(1, nb + 1),
                  "bin_from": [0.0] + DAMAGE_EDGES[1:-1],
                  "bin_to": [0.0] + DAMAGE_EDGES[2:],
                  "interpolation": [0.0] + [(DAMAGE_EDGES[i] + DAMAGE_EDGES[i + 1]) / 2 for i in range(1, nb)],
                  "damage_type": [0] * nb}
                 ).to_csv(os.path.join(d, "damage_bin_dict.csv"), index=False)

    pd.DataFrame({"bin_index": range(1, N_IBINS + 1), "depth_from_m": DEPTH_EDGES[:-1],
                  "depth_to_m": DEPTH_EDGES[1:]}).to_csv(os.path.join(d, "intensity_bin_dict.csv"), index=False)

    pd.DataFrame({"event_id": range(1, len(EVENT_RPS) + 1)}).to_csv(os.path.join(d, "events_p.csv"), index=False)
    pd.DataFrame({"event_id": range(1, len(EVENT_RPS) + 1), "return_period": EVENT_RPS,
                  "annual_rate": event_rates()}).to_csv(os.path.join(d, "event_dict.csv"), index=False)

    # Occurrence: scatter each event over a 10,000-year timeline at its annual rate.
    periods = 10000
    rng = random.Random(42)
    occ = []
    for ev, rate in enumerate(event_rates(), start=1):
        n = round(rate * periods)
        for p in rng.sample(range(1, periods + 1), n):
            occ.append((ev, p, p, 8, 26))
    occ.sort(key=lambda r: (r[1], r[0]))
    pd.DataFrame(occ, columns=["event_id", "period_no", "occ_year", "occ_month", "occ_day"]).to_csv(
        os.path.join(d, "occurrence_lt.csv"), index=False)

    pd.DataFrame({"return_period": [1000, 500, 250, 200, 100, 50, 25, 20, 10]}).to_csv(
        os.path.join(d, "returnperiods.csv"), index=False)

    # Binary versions that the Oasis engine reads
    for kind, f, extra in [("footprint", "footprint", f"-x {d}/footprint.idx -m {N_IBINS}"), ("vulnerability", "vulnerability", f"-d {len(DAMAGE_EDGES)-1}"),
                           ("damagebin", "damage_bin_dict", ""), ("eve", "events_p", ""),
                           ("occurrence", "occurrence_lt", f"-P {periods}"),
                           ("returnperiods", "returnperiods", "")]:
        cmd = f"csvtobin {kind} {extra} -i {d}/{f}.csv -o {d}/{f}.bin"
        if os.system(cmd) != 0:
            raise SystemExit(f"failed: {cmd}")
    print("wrote", d)

def write_exposure():
    d = os.path.join(HERE, "exposure")
    os.makedirs(d, exist_ok=True)
    loc, keys, sources = [], [], []
    for i, s in enumerate(SITES, start=1):
        if s[0] in PUBLISHED_COST_USD:
            tiv, src = PUBLISHED_COST_USD[s[0]]
        else:
            tiv, src = s[2] * COST_PER_MW[s[1]], f"Estimate: {s[2]} MW x USD {COST_PER_MW[s[1]] / 1e6:.2f}m per MW"
        sources.append({"LocNumber": f"L{i:02d}", "LocName": s[0], "BuildingTIV_USD": round(tiv), "ValueSource": src})
        loc.append({"PortNumber": "NEPAL1", "AccNumber": "DEMO", "LocNumber": f"L{i:02d}", "LocName": s[0],
                    "Latitude": s[3], "Longitude": s[4], "CountryCode": "NP",
                    "OccupancyCode": 1300 if s[1] == "hydro" else 1301, "ConstructionCode": 5000,
                    "LocPerilsCovered": PERIL, "BuildingTIV": tiv, "OtherTIV": 0, "ContentsTIV": 0, "BITIV": 0,
                    "LocCurrency": "USD"})
        keys.append({"LocID": i, "PerilID": PERIL, "CoverageTypeID": 1, "AreaPerilID": i,
                     "VulnerabilityID": VULN_ID[s[1]]})
    pd.DataFrame(loc).to_csv(os.path.join(d, "location.csv"), index=False)
    pd.DataFrame(keys).to_csv(os.path.join(d, "keys.csv"), index=False)
    pd.DataFrame(sources).to_csv(os.path.join(d, "value_sources.csv"), index=False)
    print("wrote", d)

def write_settings():
    s = {
        "model_supplier_id": "Humzah", "model_name_id": "NepalFlood", "number_of_samples": 100,
        "model_settings": {"event_set": "p", "event_occurrence_id": "lt"},
        "gul_threshold": 0, "gul_output": True,
        "gul_summaries": [
            {"id": 1, "ord_output": {"elt_moment": True, "alt_period": True, "return_period_file": True,
                                     "ept_full_uncertainty_aep": True, "ept_full_uncertainty_oep": True}},
            {"id": 2, "oed_fields": ["LocNumber"], "ord_output": {"elt_moment": True, "alt_period": True}},
        ],
    }
    with open(os.path.join(HERE, "analysis_settings.json"), "w") as f:
        json.dump(s, f, indent=2)

if __name__ == "__main__":
    write_exposure()
    write_model("jrc", "jrc")
    write_model("aqueduct", "aqueduct")
    write_settings()
