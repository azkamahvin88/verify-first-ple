# artifacts/

This directory is populated ONLY by the official evaluation runner:

```bash
uv run python eval/run.py <path-to-this-harness>
```

from a checkout of `google-research/ple` (see `../README.md`). It must
contain the unpacked outputs the harness produced on the 29 public dev
tasks, exported by `eval/run.py` — never files created or edited by hand,
by another harness, or by another model (competition fair-play rules).

Status at the time this repo was drafted (1 Dec 2026): **not yet populated**.
Generating it needs, on the operator's machine, Docker + `uv`, a Hugging
Face read token (the dev dataset is gated — accept its terms first), and
either a Google Cloud project for the model proxy or a personal API key
for local runs. See `../README.md` § "Generating artifacts/ (operator steps)".
