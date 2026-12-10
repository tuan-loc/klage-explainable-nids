# Running with Docker

## Prerequisites

- Docker + Docker Compose plugin installed on the Ubuntu server.
- The real pipeline artifacts downloaded from Kaggle into `data/processed/` (not included in the image - `adjacency_matrix.pkl` alone is ~800MB, so it's mounted as a read-only volume instead of baked into the build).
- A `.env` file in the project root (copy `.env.example`) with `GROQ_API_KEY` set, so on-demand LLM report generation works.

## Default: simulate mode + dashboard (bridge networking)

```bash
cp .env.example .env   # fill in GROQ_API_KEY
docker compose up --build -d
```

- Dashboard: `http://<server-ip>/` (nginx serves the built React app and reverse-proxies `/api`, `/static`, `/ws` to the backend container - see `dashboard/nginx.conf`).
- Backend directly (debugging): `http://<server-ip>:8000/api/health`.

This covers everything except real packet capture: simulate mode (test-set replay through the live model), the knowledge graph view, metrics, and on-demand LIME/SHAP explain + LLM report generation.

## Real packet capture mode

`cicflowmeter` needs to see the host's actual network interface, which Docker's default bridge network does not expose (a bridge-network container only sees its own private veth, not host traffic). Compose's default networking is deliberately left isolated rather than always running host-networked, since that gives up container network isolation for every session, not just the ones that need capture.

For an actual capture demo, run the backend with host networking for that session:

```bash
docker build -t klage-backend ./backend
docker run --rm -it \
  --network host \
  --cap-add=NET_ADMIN --cap-add=NET_RAW \
  --env-file .env \
  -e CAPTURE_INTERFACE=eth0 \
  -v "$(pwd)/data/processed:/data/processed:ro" \
  klage-backend
```

With `--network host`, the backend binds directly to the server's own `localhost:8000` (no port mapping needed/possible). Point the dashboard at it:

```bash
docker run --rm -p 80:80 -e VITE_API_BASE=http://<server-ip>:8000 klage-dashboard
```

(`VITE_API_BASE` is a *build-time* Vite env var - if you rebuild the dashboard image with it set, `npm run build` bakes that backend address into the static bundle; see `dashboard/.env.development` for the equivalent used by `npm run dev` locally.)

Before trusting any capture-mode prediction, verify the column mapping on the actual server first:

```bash
docker exec -it <backend-container> python -m capture.cicflowmeter_bridge --inspect-columns eth0
```

This is required per `backend/capture/cicflowmeter_bridge.py`'s own docstring - the column mapping is a best-effort guess, not yet verified against a real capture, and was written against a Windows/Npcap testing setup. On Linux the interface name and capture permissions differ (root or `CAP_NET_RAW`/`CAP_NET_ADMIN`, no Npcap needed), and the tool must be re-verified independently of the OS it was drafted on.
