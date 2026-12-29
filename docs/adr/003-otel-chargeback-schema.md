# ADR 003 · Align ledger fields with OpenTelemetry

**Status** Accepted

## Context

Finance needs cost ownership and platform teams need token totals that can be compared with OpenTelemetry conventions.

## Decision

Export admitted request cohorts in JSON and CSV. Use the GenAI provider, request model, input, output, and cache-read attributes from the [OpenTelemetry GenAI conventions](https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0). Include legacy `gen_ai.system` as a provider alias. Add scenario, cohort size, project, team, cost center, and estimated cost as local chargeback fields. Serialize USD estimates as exact decimal strings.

## Consequences

Consumers can reconcile cohort cost and token totals within each scenario. Add the cache-read field only when analyzing the composition of input usage, since total input already includes cache reads. Exports contain no prompts, responses, or individual trace spans.
