# RoCinema

An experimental cinematic filmmaking toolkit built around Roblox Studio, Rojo, Luau and Python. The goal is to describe a scene with data and use a reproducible production workflow instead of manually scripting every camera take.

**Status:** Phase 1 prototype, not a released Studio plugin.

## What's included

- Scene, stage and projector scripts in `src/`
- Sample film definitions and presets in `film.json`, `films/` and `presets/`
- Python screenwriting, capture, rendering and production tools in `tools/`
- Rojo project mapping and the original technical audit

## Getting started

Install Python 3, FFmpeg, eSpeak NG, Rojo and Roblox Studio. From this directory, review the CLI options before attempting a production run:

```sh
python3 tools/produce.py --help
python3 tools/film.py --help
```

The native capture workflow was developed with Studio under Vinegar on Linux. Actual Studio login, rendering and recording depend on the host environment. Generated videos, compiled places and caches are intentionally not included in this source snapshot.

See [AUDIT.md](AUDIT.md) for implementation details and upstream references. Distributed under the existing [MIT license](LICENSE).
