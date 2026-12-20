# Sorcecode Cloudflare URL Extractor

A Flask-based URL extraction API adapted to run on Cloudflare Workers using the Python Workers runtime.

## Endpoints

- `/` — simple browser interface
- `/health` — health check
- `/api/extract?url=https://example.com` — extracts HTTP(S) URLs from HTML

## Deploy locally

Requirements: Python 3.13+, Node.js, and uv.

```bash
uv sync --group dev
uv run pywrangler login
uv run pywrangler deploy
```

After deployment, test:

- `https://YOUR-WORKER.workers.dev/health`
- `https://YOUR-WORKER.workers.dev/api/extract?url=https%3A%2F%2Fexample.com`

## Cloudflare Git integration

Use the repository root as the project root. The project intentionally uses `pyproject.toml`; do not add a root `requirements.txt`.

## Runtime note

Cloudflare Workers run in a constrained environment. The upstream fetch is performed with the Workers runtime's JavaScript Fetch API, not Python `requests`. Some target websites may block Cloudflare datacenter requests or require browser JavaScript; this API extracts the HTML response it receives and does not execute the target page's JavaScript.
