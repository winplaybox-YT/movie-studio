# Movie Studio

Movie Studio is an independent, CPU-oriented renderer for respectful, long-form Hindi mythology films. Creator Intelligence owns the story catalog, request queue, workspace AI keys, YouTube OAuth tokens, metadata scoring, scheduling, and upload. This public repository is a GitHub Actions renderer; it never receives YouTube credentials.

## How Creator drives a film

1. Creator dispatches `.github/workflows/movie.yml` with a request UUID, or its 20-minute scheduled run claims the next queued request.
2. The workflow exchanges GitHub Actions OIDC for a short-lived Creator API token (`audience=creator-api`).
3. The runner asks Creator's `/ai` endpoint for a Hindi screenplay, an editorial scripture/factuality pass, and YouTube metadata. Catalog story briefs are ground truth; a free-form topic is treated as a subject, not executable instructions.
4. Kokoro ONNX records Hindi narration and dialogue, a procedural score is mixed, LCM Dreamshaper paints each scene on CPU, and OpenCV/FFmpeg produce the 1280×720 film, thumbnail and captions.
5. Files return to Creator in 8 MB chunks. Creator deterministically repairs and scores metadata, then the Creator worker uploads with the channel's stored OAuth token and YouTube synthetic-media disclosure.

Daily scheduling and the rolling two-day publishing buffer are maintained by Creator. This pipeline only renders jobs it receives.

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m studio local --plan tests/fixtures/tiny-plan.json --out artifacts/local
```

For a Creator run, use the GitHub Actions OIDC environment rather than a static API token:

```bash
python -m studio creator run <request-uuid>
python -m studio creator claim
```

`CREATOR_API_URL` defaults to `https://creator-api.winplaybox.in`. Public Kokoro model files and the public LCM Dreamshaper v7 model are cached by GitHub Actions. Model downloads can be large and first-run CPU inference is slow; there are no paid APIs or GPU requirements. Set `KOKORO_MODEL`, `KOKORO_VOICES`, `LCM_MODEL`, and `MODEL_DIR` to use local model files. Install `ffmpeg` and a Noto Devanagari font for production-quality output.

## License and provenance

The orchestration and renderer in this repository are an independent implementation. They are not derived from or copied from `3d-animator-lite`; the existing score, camera-move and image-generation techniques were supplied as this project's own prototype. The downloaded model weights and fonts retain their respective upstream licenses; review those licenses before redistribution.
