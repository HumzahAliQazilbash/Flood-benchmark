# Asset values: how they were set

The model needs a value for each site, the amount at risk. No lender's or investor's exposure values are used here. Instead, each site's value comes from a published project cost, or from an estimate based on capacity where no cost has been published.

## Method

1. **Search.** Public sources were searched for each site's total project cost.
2. **Published costs.** Seven sites have one, and the model uses it directly.
3. **Estimates.** For the other sites, value is capacity × USD 1.87m per MW. That's the average cost per MW of the five hydro projects with published costs.
4. **Currency.** Rupee figures are converted at NPR 135 per USD.

Each site's value and source are listed in `exposure/value_sources.csv`.

## Published costs

| Site | Capacity | Published cost | Approx. USD per MW | Source |
|---|---|---|---|---|
| Upper Trishuli-1 | 216 MW | USD 647m | 3.00m | [Korea JoongAng Daily](https://www.koreajoongangdaily.com/business/deadly-flood-in-nepal-threatens-647-million-korealed-hydropower-project/12847739) |
| Upper Trishuli-3A | 60 MW | USD 125.8m | 2.10m | [MDWiki](https://mdwiki.org/wiki/Upper_Trishuli_3A_Hydropower_Station) |
| Upper Trishuli-3B | 37 MW | NPR 8.22bn, including interest | 1.65m | [Himalayan Times](https://thehimalayantimes.com/business/construction-of-37mw-upper-trishuli-iii-b-hydel-starts/) |
| Super Trishuli (control) | 100 MW | about USD 136.2m | 1.36m | [Power Technology](https://www.power-technology.com/marketdata/super-trishuli-nepal/) |
| Rasuwagadhi | 111 MW | NPR 18.47bn, after cost overruns | 1.23m | [Republica](https://myrepublica.nagariknetwork.com/news/completion-of-rasuwagadhi-hydropower-project-pushed-back-for-another-six-months-cost-increases-to-rs-18-47-billion) |
| Nuwakot solar (2 parcels) | 25 MW | about NPR 4bn (2017 estimate) | 1.19m | [Dainiki](https://dainiki.com/7377) |

No reliable cost was found for Sanjen. The one source found gave figures that don't reconcile.

## Effect on results

For comparison only: the first version of the model, now replaced, valued every hydro site at USD 2.5m per MW and solar at USD 0.8m per MW. The current model does not use these rates.

| | First version | Published costs |
|---|---|---|
| Portfolio value | USD 1.81bn | USD 1.50bn |
| Average annual loss, JRC | USD 27.3m | USD 16.5m |
| Average annual loss, Aqueduct | USD 4.0m | USD 2.7m* |
| 1-in-100 year loss (OEP), JRC | USD 337m | USD 199m |
| 1-in-100 year loss (OEP), Aqueduct | USD 58m | USD 40m* |

\* These Aqueduct figures treat Chilime and Langtang Khola as river channel, as the earlier versions did. Aqueduct's 1 km cells are now counted as flooding these sites, which raises the Aqueduct results to USD 5.1m a year and USD 72m at 1-in-100. See the README for current results.

**What this shows:**
- **Loss estimates scale directly with value.** Rasuwagadhi drives most of the JRC loss. Its value fell from USD 278m to USD 137m, so JRC losses fell by about 40%.
- **The main findings hold.** JRC still gives about six times the loss of Aqueduct, and the sites with the most reported damage still show no modelled loss.
- **A generic rate per MW is a weak assumption for Nepal.** Published hydro costs here range from about USD 1.2m to 3.0m per MW, and several are well below the USD 2.5m rule of thumb that the first version used.

## Why the average and not the median

Estimated sites use the average cost per MW of the five published hydro projects, about USD 1.87m. The median, which is not used, would be about USD 1.65m. The average is higher mainly because of Upper Trishuli-1, at about USD 3.0m per MW. With only five data points, that one project raises every estimated site's value by roughly 13% compared with using the median.

## Devighat: reported damage exceeds its estimated value

Devighat is a 14.1 MW plant built in 1984, so it is about 42 years old. With no published cost, its estimated value is 14.1 MW × USD 1.87m, or about USD 26m. Its reported preliminary damage is NPR 4.54bn, or about USD 34m. That's more than the whole plant's estimated value.

A model can't lose more than 100% of the value it is given, so here the asset value is the limiting factor, not the damage curve. The value was **not** raised to match the reported damage, because that would tune the model to the answer.

The gap has several likely causes:
- **Age.** A per-MW estimate based on recent projects understates the cost of rebuilding an old plant at today's prices.
- **Scope.** The reported damage may cover more than the plant itself, such as the intake and canal, sediment clearance or transmission lines.
- **Preliminary figures.** Early damage estimates are uncertain and may change.

If a published replacement cost for Devighat is found, it should be used, as for the other seven sites.

## Limitations

- **Not replacement costs.** These are construction costs from when each figure was reported, between about 2017 and 2026. They are not inflation-adjusted, so older projects are likely undervalued.
- **One exchange rate.** All rupee figures use NPR 135 per USD. The rate at the time each cost was reported was lower, so older rupee costs are understated in dollars.
- **Different scopes.** Some figures include interest during construction and some don't.
- **Physical damage only.** Lost revenue while plants are offline (business interruption) isn't modelled. For hydropower this is often the larger loss.
