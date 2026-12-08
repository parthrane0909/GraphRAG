# Cloudflare Tunnel deployment guide

This guide exposes **only the GraphRAG frontend** through Cloudflare Tunnel. FastAPI, Ollama and Neo4j stay on localhost. No real tunnel token, credential, private domain or generated tunnel credential is included.

## Local topology

```text
Browser
  -> Cloudflare (optional Tunnel / Access)
  -> http://localhost:5185        GraphRAG frontend only
       /api/*  -> http://localhost:8010   FastAPI (local)
                     -> Neo4j bolt://localhost:7687 (local)
                     -> Ollama http://localhost:11434/v1 (local)

Neo4j Browser http://localhost:7474   local only
Ollama        localhost:11434          local only
FastAPI       localhost:8010           local only
```

Do **not** run Cloudflare Tunnel against ports `8000`, `8010`, `11434`, `7474`, `7687`, or any other backend. Port `8000` can belong to an unrelated application; it is not the GraphRAG target in this topology. Only publicly expose the intended frontend.

## Prerequisites

- Existing GraphRAG backend + frontend setup.
- Neo4j and, if used, Ollama running locally.
- `cloudflared` installed. Check `cloudflared --version`.
- No `.env`, database volume, model weight, generated dataset, API key or tunnel credential in Git.
- Application-level authorization is not added by this tunnel guide. GraphRAG itself currently has no app login; protect a private demo with **Cloudflare Access**.

### Local startup

**Terminal 1 — infrastructure (optional Ollama profile):**

```bash
docker compose up -d neo4j
docker compose --profile llm up -d
# first time only, after the Ollama model is not already present:
docker compose exec ollama ollama pull qwen2.5:0.5b
```

**Terminal 2 — backend:**

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8010
```

Ensure `LOCAL_LLM_BASE_URL=http://localhost:11434/v1`, `LOCAL_LLM_MODEL=qwen2.5:0.5b`, and `LLM_PROVIDER=local` in `backend/.env`; do not put secrets in frontend.

**Terminal 3 — frontend:**

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5185 --strictPort
```

The checked-in Vite `server.port` is `5185`. `VITE_API_TARGET` defaults to `http://localhost:8010`; set it only when FastAPI listens on a different local target:

```bash
VITE_API_TARGET=http://localhost:8010 npm run dev -- --host 127.0.0.1 --port 5185 --strictPort
```

Windows PowerShell uses `$env:VITE_API_TARGET='http://localhost:8010'`; Windows CMD uses `set VITE_API_TARGET=http://localhost:8010`.

Browser API calls use relative `/api/v1/...`. Vite proxies `/api` to FastAPI. `VITE_API_TARGET` is read by the Vite server, not exposed as a browser API URL. Build-time production browser code has no localhost backend URL.

Check before sharing a tunnel:

```bash
curl -i http://localhost:8010/api/v1/health
curl -i http://localhost:8010/api/v1/status
curl -i http://localhost:5185/api/v1/health   # through Vite proxy
curl -i http://localhost:5185/                # frontend
```

Health says `app: GraphRAG for Scientific Literature`. Confirm no service other than the intended frontend is given to `cloudflared`.

## `cloudflared` installation

Use current official instructions at `https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/`. Example Debian/Ubuntu package install (no token):

```bash
curl -L --output cloudflared.deb \
  https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
sudo dpkg -i cloudflared.deb
cloudflared --version
```

Downloading `cloudflared.deb` is a local temporary artifact; remove it if unwanted. Do not commit it.

## Temporary Quick Tunnel — development / demonstration

With only local frontend port `5185` running:

```bash
cloudflared tunnel --url http://localhost:5185
```

`cloudflared` prints an ephemeral `https://<random>.trycloudflare.com` address. Open that address. Stop with **Ctrl+C**. No `VITE_API_TARGET` change is needed: browser `/api` requests are same-origin; Vite on localhost forwards `/api` to FastAPI `8010`. The checked-in restricted Vite `allowedHosts` entry `.trycloudflare.com` permits Cloudflare Quick Tunnel hostnames; host validation is not disabled globally. Named production serving need not rely on Vite host checks.

### Quick Tunnel limitations + security

- Development/demo only; not a production stability guarantee.
- Random ephemeral URL; it changes after restart and has no stable custom domain or normal uptime commitment.
- No application authentication is added automatically. Anyone with the URL can use GraphRAG unless protection is added. For a private demo, use a **Named Tunnel + Cloudflare Access**, not an unprotected Quick Tunnel.
- Cloudflare Tunnel encrypts transport; it does not make an unauthenticated app private by itself.
- Do not expose source `.env`, Neo4j Browser, Ollama, FastAPI `/docs`, private article data or credentials. Confirm what your app intentionally publishes.
- Ctrl+C closes the tunnel; it does not delete application or database data.

### Cloudflare Access for a private demonstration

For a private named-tunnel demo, in Cloudflare Zero Trust create an **Access application** for the public hostname. Choose a policy allowing only intended users (for example email allowlist + required MFA), deny all others, set a short session duration, and verify an unauthenticated request is challenged. Keep FastAPI/Ollama/Neo4j on localhost. No real Cloudflare Access token or team domain belongs in `.env`, Git, or logs.

## Named Cloudflare Tunnel — stable domain

Credentials are stored in `$HOME/.cloudflared`, outside this repository. Use a placeholder hostname `graphrag.example.com` below; replace it only in your private shell/config, not in committed docs.

```bash
cloudflared tunnel login
cloudflared tunnel create graphrag
cloudflared tunnel list
# Route your own DNS hostname (example placeholder, not a real domain):
cloudflared tunnel route dns graphrag graphrag.example.com
```

Obtain `<TUNNEL_ID>` from `cloudflared tunnel list`. Create `$HOME/.cloudflared/config.yml` **outside Git**:

```yaml
tunnel: <TUNNEL_ID>
credentials-file: /home/<USER>/.cloudflared/<TUNNEL_ID>.json

ingress:
  - hostname: graphrag.example.com
    service: http://localhost:5185
  - service: http_status:404
```

```bash
cloudflared tunnel run graphrag
# or:
cloudflared tunnel --config "$HOME/.cloudflared/config.yml" run graphrag
```

The ingress destination is **only** `http://localhost:5185`. The frontend proxies `/api`; do not add separate public `/api`, Ollama, Neo4j, or FastAPI ingress. `http_status:404` catch-all prevents accidentally forwarding other hostnames.

### Named-tunnel environment

- `VITE_API_TARGET` is not needed for public browser requests; keep it pointed at local FastAPI `http://localhost:8010` for local development.
- Public `CORS_ORIGINS` is not needed for same-origin `/api`. If another *trusted* same-app frontend origin exists, allow only that origin; never use `*` with credentials.
- Add no Cloudflare tunnel token or credential file to `.env`; `cloudflared tunnel login`, `create`, `route`, and `run` use Cloudflare's own storage. A remotely managed tunnel token, if chosen, belongs only in secret storage and `cloudflared tunnel run --token <TOKEN>`, **not committed or printed**. The command shape with `<TOKEN>` is a placeholder, not an actual token.
- Register Cloudflare Access on the named public hostname. `.trycloudflare.com` allowance is irrelevant to named-domain production.

## Production frontend serving — not Vite development

Do not expose `npm run dev`. Build:

```bash
cd frontend
npm run build
```

Serve `frontend/dist` with Nginx, Caddy, or another production static server bound to localhost. Proxy `/api/*` to `http://127.0.0.1:8010`. Preserve `/api`, forward `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`; serve `index.html` fallback for client-side Vue Router routes. No GraphRAG browser API needs rewriting to a backend public URL. Cloudflare sends public traffic only to this production server on `localhost:5185`.

### Caddy example (production, local HTTP behind Cloudflare)

```caddyfile
http://127.0.0.1:5185 {
    root * /absolute/path/to/GraphRAG/frontend/dist
    encode zstd gzip

    handle /api/* {
        reverse_proxy 127.0.0.1:8010
    }

    handle {
        try_files {path} /index.html
        file_server
    }
}
```

### Nginx example (production, local HTTP behind Cloudflare)

```nginx
server {
    listen 127.0.0.1:5185;
    root /absolute/path/to/GraphRAG/frontend/dist;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8010;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Cloudflare terminates public TLS; local Caddy/Nginx can remain HTTP on loopback. Keep FastAPI `--host 127.0.0.1`; never expose `0.0.0.0` solely for Cloudflare because local tunnel requires only loopback.

`vite preview` can verify built assets + its `/api` proxy locally, but it is **not** the recommended production server. Its checked-in proxy exists for staging verification only.

## SSE, WebSockets, streaming

Current GraphRAG uses ordinary FastAPI request/response JSON. **No SSE, `EventSource`, WebSocket, WebSocket route, `StreamingResponse`, or LLM streaming is used.** Ollama is called non-streaming. No current SSE/WebSocket Cloudflare adjustment is required. If streaming is added, test through the actual tunnel; check proxy flushing/no-buffering, idle + read timeouts, reconnects, frame/message limits, access policy, and WebSocket handshake routing. Do not assume Quick Tunnel behavior without testing.

## Shutdown

1. **Ctrl+C** `cloudflared`.
2. **Ctrl+C** Vite/production frontend.
3. **Ctrl+C** FastAPI.
4. Optional infrastructure shutdown **without deleting data:**

```bash
docker compose down       # keeps named volumes
# or
docker compose stop       # stops services; keeps volumes
```

Stop only services started for this app; do not stop unrelated localhost applications. **Never** run `docker compose down -v`, delete Docker volumes, or remove Neo4j data just to remove a tunnel. Removing a named tunnel, DNS route, Access policy, or Cloudflare credentials is separate explicit account cleanup; it does not require touching GraphRAG data.

## Troubleshooting

| Symptom | Check |
|---|---|
| `401 Authentication required` on `/api/v1/health` | Port `8000` may serve another app. GraphRAG has no 401 auth here; verify `VITE_API_TARGET=http://localhost:8010`, backend on `8010`, and `GET localhost:8010/api/v1/health` says GraphRAG. Do not disable another app's auth. |
| `401/403` from Cloudflare before GraphRAG | Cloudflare Access policy/session; verify user allowlist + MFA; no app token is supplied by this repo. |
| `Blocked request. This host is not allowed.` / `allowedHosts` | Check Vite host; `.trycloudflare.com` is narrowly allowed. Do not set `allowedHosts: true`. Named production uses real server host checks. |
| Page loads but `/api` fails | `VITE_API_TARGET`, FastAPI `8010`, Neo4j, Ollama, browser network request to same-origin `/api/v1`, backend logs sanitized. Vite restart after env changes. |
| `502` / `504` | FastAPI, Neo4j, Ollama, proxy target, timeout; inspect local + Cloudflare logs. No fabricated answer is returned. |
| Page `404` on refresh | SPA history fallback `/index.html`; Vite dev handles it; Nginx/Caddy production needs `try_files`. |
| `/api/v1/health` returns another app | Port/service collision; use strict free port + correct target; don't kill an unrelated process without explicit permission. |
| Ollama model unavailable | `docker compose exec ollama ollama pull qwen2.5:0.5b`, `docker compose exec ollama ollama list`, `/api/v1/status`. |
| Neo4j unavailable | `docker compose ps neo4j`, `docker compose logs -f neo4j`, `NEO4J_*`, do not destroy volume. |

## Verification status for this repository

On 2026-12-08, a temporary Quick Tunnel was started against local GraphRAG on `localhost:5185`.
The public root, `/api/v1/health`, and `/api/v1/status` responded successfully through Cloudflare;
the API health identified GraphRAG. Initial public DNS resolution can take a few seconds. The
temporary tunnel was stopped; no tunnel URL, token, credential, real domain or generated tunnel
configuration was committed. **Cloudflare Access, named-domain routing, production Nginx/Caddy,
and a separately managed production deployment were documented but not claimed as tested.**
Production build + built frontend `/api` proxy + local `/api/v1/health` were separately verified.
Other services/tunnels on the shared machine were not modified.
