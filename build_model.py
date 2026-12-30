"""
Build a simple Oasis LMF flood model for the 2026 Nepal (Bhotekoshi-Trishuli) benchmark sites.

Run:  python build_model.py
It reads the inputs/ folder through lookup.py, then writes:
  exposure/location.csv          OED location file (the assets and their values)
  exposure/keys.csv              which hazard cell and damage curve each asset uses
  exposure/value_sources.csv     each asset's value and where it came from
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
# Sites, values, damage curves and depths now come from inputs/ via lookup.py.
from lookup import run_lookup, load_damage_curves
SITES, COST_PER_MW = run_lookup()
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
CURVES = load_damage_curves()   # {vulnerability_id: (depths, damage ratios)}, from inputs/damage_curves.csv
UNCERTAINTY = 0.15   # ASSUMPTION: coefficient of variation of the damage ratio
DAMAGE_EDGES = [0, 0.0001, 0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0]

def mean_damage(vid, depth):
    xs, ys = CURVES[vid]
    return float(np.interp(depth, xs, ys))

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
        for s in SITES:
            rps, depths = s["depths"][rps_key]
            depth = depth_at_rp(rp, rps, depths)
            rows.append((ev, s["loc_id"], depth_to_bin(depth), 1.0))   # ASSUMPTION: no hazard uncertainty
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

# ---------------------------------------------------------------- 5. Financial terms (Oasis FM)
# ASSUMPTION: an illustrative lender view. Each plant carries a deductible of 5% of its value
# (the first 5% of value lost is retained by the owner), and the lender holds 30% of what remains.
# Lender loss per plant = 30% x max(0, ground-up loss - 5% of value).
DEDUCTIBLE_SHARE_OF_VALUE = 0.05
LENDER_SHARE = 0.30

def write_exposure():
    d = os.path.join(HERE, "exposure")
    os.makedirs(d, exist_ok=True)
    loc, keys, sources = [], [], []
    for s in SITES:
        i, ln = s["loc_id"], f"L{s['loc_id']:02d}"
        sources.append({"LocNumber": ln, "LocName": s["name"], "BuildingTIV_USD": round(s["tiv"]),
                        "ValueSource": s["value_source"]})
        loc.append({"PortNumber": "NEPAL1", "AccNumber": "DEMO", "LocNumber": ln, "LocName": s["name"],
                    "Latitude": s["latitude"], "Longitude": s["longitude"], "CountryCode": "NP",
                    "OccupancyCode": s["occupancy_code"], "ConstructionCode": s["construction_code"],
                    "LocPerilsCovered": PERIL, "BuildingTIV": s["tiv"], "OtherTIV": 0, "ContentsTIV": 0, "BITIV": 0,
                    "LocCurrency": "USD",
                    # deductible written as an amount (DedType 0) so its meaning is unambiguous
                    "LocPeril": PERIL, "LocDed1Building": round(DEDUCTIBLE_SHARE_OF_VALUE * s["tiv"], 2), "LocDedType1Building": 0,
                    })
        keys.append({"LocID": i, "PerilID": PERIL, "CoverageTypeID": 1, "AreaPerilID": i,
                     "VulnerabilityID": s["vulnerability_id"]})
    pd.DataFrame(loc).to_csv(os.path.join(d, "location.csv"), index=False)
    # One account and one policy. The deductible sits on each location; the lender share on the policy.
    # The lender's 30% share is applied as a policy layer: one layer from zero up to the whole
    # portfolio value, with LayerParticipation = 30%.
    total_value = sum(s["tiv"] for s in SITES)
    pd.DataFrame([{"PortNumber": "NEPAL1", "AccNumber": "DEMO", "PolNumber": "POL1",
                   "PolPerilsCovered": PERIL, "AccCurrency": "USD", "LayerNumber": 1,
                   "LayerParticipation": LENDER_SHARE, "LayerAttachment": 0,
                   "LayerLimit": round(total_value, 2)}]).to_csv(os.path.join(d, "account.csv"), index=False)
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
        # Insured loss: ground-up loss after the financial terms (the lender's share)
        "il_output": True,
        "il_summaries": [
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
    write_model("jrcbuf", "jrcbuf")
    write_settings()
