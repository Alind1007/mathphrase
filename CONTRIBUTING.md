# Contributing

When reporting a reading problem, include a small synthetic expression, the
current wording, the expected wording, and why a listener could misinterpret it.
If relevant, name the speech engine and language. Keep personal documents and
recordings private.

For a change, add a failing example in `test_mathphrase.py` first. Include a
second expression where moving a closing brace changes the meaning. Cover
malformed input if you add syntax. Confirm the [speech guide](docs/SPEECH_GUIDE.md)
and CLI examples reflect actual output.

```sh
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
python -m unittest -v
python -m examples.demo
```

Keep the runtime dependency-free. The CLI is an application entry point, so
exercise it through a built and installed wheel for packaging changes.
Describe the actual checks, limitations and AI assistance. Contributions must
be yours to share under MIT. Reviewers should check adjacent operations, missing
arguments, error offsets, bounded input handling, batch recovery and the effect
on existing readings.
