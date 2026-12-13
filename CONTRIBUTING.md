# Contributing

When reporting a reading problem, include a small synthetic expression, the current wording, the wording you expected and why a listener could misinterpret it. If relevant, name the speech engine and language. Keep personal documents and recordings private.

For a change, add a failing example in test_mathphrase.py first. Include a second expression where moving a closing brace changes the meaning. Cover malformed input if you add syntax. Run `python -m unittest -v` on Python 3.10 or later.

Keep the runtime dependency-free. Describe how you checked the result and disclose AI assistance. Contributions must be yours to share under MIT. Reviewers should check adjacent operations, missing arguments and the effect on existing readings.
