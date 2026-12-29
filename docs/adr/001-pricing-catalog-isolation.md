# ADR 001 · Isolate reference pricing

**Status** Accepted

## Context

Model rates vary by provider, deployment, and date. Scenario results need a repeatable price basis.

## Decision

Store USD rates per million input, output, and cached input tokens in a dated, source-linked YAML catalog. Validate it with Pydantic and bundle it in the Python package. Allow explicit catalog overrides. Treat tier and latency bands as planning categories.

## Consequences

Price updates can be reviewed independently of simulation code. Each run uses one snapshot. Scoped rates and unsupported add-ons limit how closely projections can match invoices.
