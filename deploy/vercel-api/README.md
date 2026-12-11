# API deployment bundle (Vercel project `actpath-api`)

The API is deployed as a small file bundle: `build.sh` downloads a pinned commit of this public
repository (including the 31 MB `data/ai_act.rl`), applies the files in `overlay/`, and Vercel's
Python runtime serves `api/index.py` with `{data,submission,actpath,scripts}/**` bundled.

Why: Vercel installs dependencies from `pyproject.toml` when it exists, which skipped
`requirements-api.txt`. The root `pyproject.toml` now declares the API runtime dependencies, so
plain Git deployments of `main` work again too.

The project's Ignored Build Step is `[ -f build.sh ] && exit 1 || exit 0`, so Git pushes without
`build.sh` at the root do not replace the working production API.
