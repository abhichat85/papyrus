## What and why

<!-- What does this change, and what problem does it solve? Link the issue. -->

## Checklist

- [ ] `pytest -q` passes, and the new behaviour has a test that fails without it
- [ ] `ruff check` and `ruff format --check` pass (`src tests scripts bench examples`)
- [ ] Parsers still never emit Markdown (everything meets at the Document IR)
- [ ] No binary fixtures committed; generators live in `tests/make_fixtures.py`
- [ ] README or docs updated if observable behaviour changed
- [ ] Added a line to the `Unreleased` section of `CHANGELOG.md`
