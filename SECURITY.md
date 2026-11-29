# Security policy

## Reporting a vulnerability

Please **do not** open a public issue for a security problem.

Use [GitHub private vulnerability reporting](https://github.com/midnight000spark/boncal/security/advisories/new)
(**Security → Report a vulnerability**). It opens a private channel to the maintainers.

If the form is not available, open an issue **without details** asking the maintainer to
establish a private channel, and share the details there.

There is deliberately no security email address in this file. Inventing one would be worse
than pointing you to the repository's own private reporting form.

## Scope

This library performs exact integer/rational calendar arithmetic. It has no mandatory
runtime dependencies and makes no network requests. Input validation, resource exhaustion
on large workloads, packaging and CI are still relevant security boundaries.

For ordinary calendar disagreements, open a public issue with a cited source. Use the
private channel if disclosing the issue would expose a vulnerability or private data.

## What to include

- the smallest example: Gregorian date, tradition (`PHUGPA` or `TSURPHU`), the expected and
  the actual result;
- the library version (`python -m boncal --version`) and the Python version;
- for a mapping disagreement, the published source you compared against, with a URL.

## What we will do

- Acknowledge the report and confirm the private channel works.
- Reproduce the smallest example and record the outcome.
- Fix it, or document it as a known limitation, and choose a release according to the
  [release policy](docs/release-policy.md). No response-time guarantee is promised.
