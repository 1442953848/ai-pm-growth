# Self-hosting

## Local Python

```bash
python -m venv .venv
# activate the environment for your shell
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8787
```

Windows helpers live in `start_local.ps1` and `deploy/`.

## Docker Compose

```bash
docker compose up --build -d
```

The app is published at `http://127.0.0.1:8787` on the host loopback interface;
data is stored in the `ai_pm_data` volume. If you intentionally expose it to a
LAN, change the Compose port binding and put it behind an authenticated HTTPS
reverse proxy.

Set optional model defaults with environment variables from `.env.example`.
Never commit `.env`.

## Production checks

- Terminate HTTPS at a reverse proxy or tunnel.
- Restrict who can reach the app.
- Persist the database and encryption key separately.
- Run regular backups and test a restore.
- Set `INTEL_DISABLE_REFRESH=1` when the deployment has no outbound network.
- Do not expose the development server directly to the public internet.

Detailed Windows, Cloudflare Named Tunnel, and Tailscale notes are in
[`deploy/README.md`](../deploy/README.md).
