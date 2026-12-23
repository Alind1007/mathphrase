# Contributing

Thank you for helping people hear math. You do not need to be a programmer.

## Fix a phrase in your language

Open `mathphrase/data/<language>.json` and change the words. `{0}` and `{1}` mark where parts of the
equation go, and a comma is a pause. Spanish, French, German and Hindi all need a native speaker's eye.
Say how a teacher would read the equation aloud in class.

For a new language, copy `en.json`, translate it, add its code to `LANGUAGES` in `mathphrase/tables.py`
and `js/src/engine.js`, and add the two short entries in `js/src/element.js`.

## Report a reading that sounds wrong

Include the LaTeX, what you heard, what you expected, and why a listener could be misled. If you use a
screen reader or Braille display, tell us which one. Please do not share private documents.

## Change the code

```sh
python -m pip install -r requirements-dev.txt
python -m unittest                     # Python
cd js && npm ci && node --test         # JavaScript
```

1. Add a failing test first. For new syntax, include a second equation where moving a brace changes the
   meaning, and one malformed example.
2. Make the same change in `mathphrase/` and `js/src/`. They are written to be read side by side.
3. If wording changed on purpose, run `python -m tools.make_golden` and review the diff.
4. Run `python -m tools.build_js`, `ruff check .` and `ruff format .`

Keep the Python package free of dependencies. If you used an AI tool, say so and check its work. By
contributing you agree to the MIT license.
