# Contributing

Thanks for helping improve Flat Plate CAD Generator! Bug reports, ideas and pull requests are welcome.

## Development setup

```bash
git clone https://github.com/<your-fork>/flat-plate-cad-generator.git
cd flat-plate-cad-generator
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
python app.py            # http://127.0.0.1:8000
```

## Ground rules

* **Keep the layers clean.** `domain/` is pure Python (no I/O, no frameworks). Use cases live in
  `services/`, one class per output file in `exporters/`, storage in `persistence/`, HTTP in `api/`.
  New concrete classes are wired in `cadgen/container.py` only.
* **Every number is tested.** If you change how weight, cut length, pierces, nesting or time are
  calculated, add or update a test with the hand calculation in a comment.
* **Inches everywhere.** Internal geometry, files and reports use inches.
* **No build step for the UI.** `static/` is plain HTML, CSS and ES modules.
* Keep pull requests focused: one feature or fix each, with a short description of the *why*.

## Pull request checklist

- [ ] `python -m pytest` passes
- [ ] New behaviour has tests
- [ ] README updated if users or API clients will notice the change

## Reporting bugs

Open an issue with the plate inputs (or the request JSON), what you expected and what you got.
If the problem is in a generated file, attach the ZIP or the relevant `expected.json`.
