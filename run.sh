#!/usr/bin/env bash
# Run the Nepal flood model in Oasis with each hazard set.
set -e
cd "$(dirname "$0")"
for hazard in jrc aqueduct jrcbuf; do
  rm -rf "runs/$hazard"
  oasislmf model run \
    --oed-location-csv exposure/location.csv \
    --oed-accounts-csv exposure/account.csv \
    --keys-data-path exposure/keys.csv \
    --model-data-dir "model_data_$hazard" \
    --analysis-settings-json analysis_settings.json \
    --model-run-dir "runs/$hazard"
  echo "Average annual loss ($hazard), ground-up:"
  cat "runs/$hazard/output/gul_S1_palt.csv"
  echo "Average annual loss ($hazard), lender share after deductible:"
  cat "runs/$hazard/output/il_S1_palt.csv"
done
