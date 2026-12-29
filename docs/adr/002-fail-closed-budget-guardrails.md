# ADR 002 · Fail closed on budget breaches

**Status** Accepted

## Context

A project can have budget left after its shared team cap is exhausted. Smaller models can preserve some throughput if enough budget remains.

## Decision

Check the combined input and output ceiling, then admit whole requests only if both monthly caps can cover their estimated cost. Deny by default. When the policy explicitly enables fallback, check a cheaper fast/mini route with the original token counts and a cache miss. Require both caps to permit that route. Complex traffic requires separate opt-in.

## Consequences

The simulator records denied and degraded volumes without charging denied requests. Deterministic cohort order exposes priority trade-offs. A production gateway needs atomic reservations across both scopes and reconciliation against actual usage.
