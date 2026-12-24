# Code Quality and Engineering Standard

This project uses a documented engineering profile rather than claiming
compliance with one universal "international coding standard." No single
standard defines every aspect of a Python desktop application and an
educational UAV simulator.

## Python conventions

- Follow PEP 8 for naming, layout, imports, and readable control flow.
- Follow PEP 257 for public module, class, and function docstrings.
- Use UTF-8 and English identifiers, comments, logs, and exception messages.
- Add type annotations to public APIs and complex data structures.
- Prefer explicit data models and small, cohesive functions over implicit
  cross-module state.
- Keep dependencies and vendored assets separate from first-party source.

## Automated quality gates

Ruff formatting and linting are enforced in CI:
- `ruff format --check` verifies consistent Python formatting at 88 columns.
- E4, E7, E9 cover pycodestyle import, statement, and syntax errors.
- F covers undefined names, unused imports/variables, and related Pyflakes checks.
- No project-wide lint suppressions are configured. The single E402 exception
  in `app.py` is intentional: Qt WebEngine environment flags must be set before
  importing Qt.

On pushes to `main`, CI applies Ruff formatting and commits formatting-only
changes when needed. Pull requests are checked without being modified. The
pipeline then compiles application and education modules and runs the complete
pure-Python regression suite.

## Numerical and simulation code

- State coordinate frames, units, sign conventions, and integration assumptions
  in module/class documentation.
- Validate public numeric inputs for dimensionality, finiteness, and valid
  ranges before changing simulator state.
- Keep deterministic, headless tests for physics, estimation, planning,
  control, and mission-state transitions.
- Add regression tests for every behavior-changing optimization.
- Preserve bounded integration steps and explicit handling of singularities,
  saturation, and invalid states.
- Do not describe educational models as flight-certified or safety-certified.

## Change-control rules

- Preserve observable UI behavior and existing public APIs unless a change is
  explicitly required and covered by tests.
- Optimize only after identifying the relevant cost (profiling or a repeatable
  benchmark); avoid speculative micro-optimizations.
- Keep the renderer separate from authoritative simulation state.
- Do not silently change controller gains, physical parameters, coordinate
  conventions, or mission safety thresholds during cleanup.
- Review numerical equivalence and regression tests before accepting a
  performance optimization.

## References

- PEP 8: https://peps.python.org/pep-0008/
- PEP 257: https://peps.python.org/pep-0257/
- Python typing specification: https://typing.python.org/en/latest/spec/
- Ruff documentation: https://docs.astral.sh/ruff/
- NASA Software Engineering Handbook, SWE-061 Coding Standards:
  https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695445/SWE-061%2B-%2BCoding%2BStandards
- NASA Software Engineering Handbook, SWE-135 Static Analysis:
  https://swehb.nasa.gov/spaces/SWEHBVD/pages/102695494/SWE-135%2B-%2BStatic%2BAnalysis

These references inform project practices. Their inclusion does not imply
formal certification or compliance with aerospace safety standards.
