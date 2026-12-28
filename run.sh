#!/usr/bin/env bash
# Run the Nepal flood model in Oasis with each hazard set.
set -e
cd "$(dirname "$0")"
for hazard in jrc aqueduct; do
  rm -rf "runs/$hazard"
  oasislmf model run \
    --oed-location-csv exposure/location.csv \
    --keys-data-path exposure/keys.csv \
    --model-data-dir "model_data_$hazard" \
    --analysis-settings-json analysis_settings.json \
    --model-run-dir "runs/$hazard"
  echo "Average annual loss ($hazard):"
  cat "runs/$hazard/output/gul_S1_palt.csv"
done
