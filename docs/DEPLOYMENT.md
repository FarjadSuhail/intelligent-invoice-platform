# Deployment runbook

## Local

Use Python 3.12 with uv, Node 22 LTS, npm and installed Ollama `qwen2.5:3b`. Run `uv sync --locked` and `uv run uvicorn intelligent_invoice_platform.api:app --host 127.0.0.1 --port 8000` from the repository root. In `frontend/` run `npm ci` and `npm run dev`. Open http://localhost:5173. For static verification run `npm run build` then `npm run preview` with no Vite API variable. Never tunnel the local inference port.

| Setting | Meaning |
|---|---|
| `VITE_API_URL` | Public backend origin without a trailing path. Unset means local loopback in development and recorded-only in production. Rebuild after changes. |
| `VITE_HOSTED` | Keep true for hosted processing. Set false only for private local inference. |
| `LIVE_UPLOADS` | Set 0 to deny POST, 1 to enable. Defaults off for Render or Groq, on for local Ollama. Explicitly set 0 on any other public host. |
| `INVOICE_PROVIDER` | Server-only choice of ollama or groq. No automatic cross-provider fallback. |
| `OLLAMA_MODEL`, `OLLAMA_FALLBACK_MODEL` | Default qwen2.5:3b. Optional alternate must already be installed locally. |
| `FRONTEND_ORIGINS` | Exact comma-separated browser origins, including scheme and port. Defaults to localhost and 127.0.0.1 on 5173. |
| `GROQ_API_KEY` | Server secret required only for enabled Groq inference. Never put it in Vite, the repository or a chat. |

The API reads process variables. Vite reads the frontend environment at build time. The example files contain no credentials.

## Recommended public demo — Vercel

Publication requires owner authorization. The following manual route does not require a Git push.

1. Sign in to a personal Vercel account and confirm [Hobby eligibility](https://vercel.com/docs/plans/hobby) and [terms](https://vercel.com/legal/terms) for a non-commercial portfolio. Stop if payment is requested.
2. Open a terminal in `frontend/`. Remove any API override from the build environment. Run `npm ci`, `npm run lint`, `npm run build` and `npm run smoke`.
3. After approval, run `npx vercel login` then `npx vercel link`. Select your personal account, create or link the project and use the current directory with the Vite preset. Confirm the dashboard has no `VITE_API_URL`. Run `npx vercel deploy --prod` only when ready to publish. Alternatively import the authorized Git revision, set root to `frontend` and output to `dist`. Do not deploy the current remote branch before these changes are integrated.
4. Open the production domain in a signed-out browser on another network. Check all three downloads, issue displays and JSON export. Verify that Live AI says unavailable, and that no PDF is posted. Only then add the verified stable production URL to README.

Static files need no function, model, cold start or API account. [Vercel limits](https://vercel.com/docs/limits) list 100 MB of static file uploads on Hobby. [Function limits](https://vercel.com/docs/functions/limitations) include 2 GB memory, up to 300 seconds with Fluid compute and a default 4.5 MB request limit. This design sends live files directly to FastAPI. No Vercel function proxies the 10 MiB files.

## Optional Render API and Groq

1. After repository approval and integration, connect the correct Git revision to a Render account. Create a Blueprint from `render.yaml`. Confirm a single Free Python service, no paid resources, manual deploys, health check `/health` and `LIVE_UPLOADS=0`. The build uses uv's locked export, omitting the unrelated sentence-transformers experiment. The blueprint contains the exact build and startup commands.
2. Replace the placeholder `FRONTEND_ORIGINS` with the verified frontend origin. Verify `GET /health` and that POST is disabled. A health check does not exercise the model. Check actual process memory before enabling inference.
3. For a separate controlled trial, use a Groq account on the Free plan only. Verify organization quotas and no paid billing. Put the key in Render's secret environment settings. Keep the provider set to groq. Enable uploads only after accepting the data transfer and resource risks. Do not share the endpoint for arbitrary public uploads.
4. Test with `curl.exe -F "file=@frontend/public/samples/b.pdf" https://YOUR-API/invoices/process`. Require a real schema-valid result and verify the source total and review flag. If the schema is unsupported, the process runs out of memory or quotas are unsafe, set `LIVE_UPLOADS=0` and keep Vercel static. Only after a successful controlled test set `VITE_API_URL` and `VITE_HOSTED=true` and rebuild. Verify CORS and the live request from the external frontend.

### Free-tier constraints checked during implementation

- [Render Free](https://render.com/docs/free) supplies 750 instance hours per workspace per month. Idle services sleep after 15 minutes and may need about one minute to wake. The filesystem is ephemeral. Build and bandwidth quotas are shared. Payment details can permit overage charges. Do not enable billing. [Free compute](https://render.com/docs/compute-plans) has 512 MB RAM and 0.1 CPU. LiteLLM and PDF parsing may exceed this. [Request duration](https://render.com/docs/render-vs-vercel-comparison) can reach 100 minutes, but the application stops waiting at 180 seconds. A separate Render upload ceiling was not established from the reviewed official pages. Test real sizes before advertising capacity.
- [Groq strict output support](https://console.groq.com/docs/structured-outputs) lists `openai/gpt-oss-20b`. LiteLLM's installed capability check returned true for `groq/openai/gpt-oss-20b`. The actual invoice schema has not been exercised on Groq. The [Free table](https://console.groq.com/docs/rate-limits) listed 10 requests/minute, 100/day, 8,000 tokens/minute and 200,000/day. Account limits can vary. The application cannot determine billing status or enforce a provider-wide daily budget. Check [provider data handling](https://console.groq.com/docs/your-data) before any transfer.
- No hosted inference or payment was used. Recheck all limits and account terms before deployment. The local model stays on the developer machine.

## Troubleshooting

A disabled POST returns 403. Also check the exact Origin and trailing slash. A 411 requires a normal length-delimited multipart request. A 413 means the body, file or pages exceed limits. A 422 usually means a missing file or insufficient selectable text. For 429 wait for quota or choose recorded mode. For 502 inspect schema support with synthetic data. For 503 check model installation or service availability. For 504 inspect cold starts and request size. Do not log prompts or document text. Rotate any exposed server credential.
