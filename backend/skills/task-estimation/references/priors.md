# Estimation priors (ported from agent-estimate v0.8)

These values are **generic priors, not calibrated to any team**. They are kept here for transparency; the `ESTIMATE_TASK` tool applies them.

## PERT formula

- `E = (O + 4M + P) / 6`
- `sigma = (P - O) / 6`
- reported typical range = `E - sigma` … `E + sigma` (floored at 0)

## Coding size tiers (minutes: O / M / P)

| Tier | O | M | P |
|---|---:|---:|---:|
| XS | 5 | 10 | 20 |
| S | 12 | 23 | 40 |
| M | 25 | 50 | 90 |
| L | 45 | 95 | 180 |
| XL | 90 | 180 | 360 |

Tier detection uses keywords (`trivial`, `small`, `medium`, `large`, `epic`), scope-list item counts, complexity concerns (database, security, API, tests, refactor) and inline file references.

## Category flat priors (minutes: O / M / P)

| Category | O | M | P |
|---|---:|---:|---:|
| brainstorm | 5 | 10 | 15 |
| research — shallow | 10 | 20 | 30 |
| research — deep | 25 | 35 | 50 |
| config / SRE | 10 | 20 | 35 |
| documentation | 10 | 25 | 45 |
| frontend — content | 15 | 25 | 40 |
| frontend — build | 40 | 60 | 90 |
| app_dev | 45 | 95 | 180 |

Non-coding priors scale by detected tier: XS 0.5, S 1.0, M 1.5, L 2.0, XL 3.0.

## Modifiers (multiplicative)

| Factor | Range | Meaning |
|---|---|---|
| spec_clarity | 0.3 – 1.3 | 0.3 = crystal-clear spec; 1.0 = normal; 1.3 = vague |
| warm_context | 0.3 – 1.15 | 0.3 = just did related work; 1.0 = cold; 1.15 = new domain |
| agent_fit | 0.9 – 1.2 | 0.9 = great fit; 1.0 = normal; 1.2 = poor fit |

Product is clamped at a floor of 0.10.

## Review overhead (additive minutes)

| Mode | Minutes |
|---|---:|
| none | 0 |
| standard | 15 |
| complex | 25 |
| 3-round | 35 |

## Provenance and limits

- Source: `agent-estimate` 0.8.0 (Apache-2.0), `core/sizing.py`, `core/pert.py`, `core/modifiers.py`, `core/task_type_models.py`.
- The upstream package states its reliability values are **local policy, unmeasured**, and that token forecasts require a caller-supplied, explicitly uncalibrated prior. CodePilot therefore reports token forecast as `unavailable`.
- Do not present these figures as measured data, SLAs or commitments.
