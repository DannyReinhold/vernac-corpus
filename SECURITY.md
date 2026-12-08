# Security policy

## Supported versions

This is a research corpus; the latest commit on `main` is the only
supported state.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting on this repository,
or contact the maintainer through their GitHub profile. Do not open a
public issue for security reports.

## What counts as a security issue here

- Committed secrets, credentials, tokens or personal data (the corpus
  hygiene rules forbid these; a leak is a real incident).
- Anything in the training/serving scripts that would expose credentials
  when reused (we pass credentials via environment variables, never
  hardcode them - regression here counts).
- Unsafe commands in documented setup scripts.

## Non-goals

The Vernac daemon itself and the vernac.org site are separate projects;
report issues for those there.
