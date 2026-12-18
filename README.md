# Lone Star Roofing — Lead Capture & Follow-Up Automation Demo

A ready-to-pitch demo of a lightweight lead-capture, instant contractor notification, Google Sheets sync, and 48-hour contractor reminder system built for small US roofing contractors—running **both** as a standalone local web app and a migration-ready WordPress site.

## Quick Start

```bash
chmod +x starter.sh
./starter.sh up
```

Other commands:
- `./starter.sh test` — runs the full Pytest suite + live Standalone & WordPress end-to-end smoke tests
- `./starter.sh status` — shows container status
- `./starter.sh logs` — tails container logs
- `./starter.sh package-wp` — builds `dist/lonestar-roofing-theme.zip` and `dist/roofing-lead-automation-plugin.zip`
- `./starter.sh down` — stops all containers

## Live Local URLs

| Service | URL |
|---|---|
| Standalone Local Roofing Site | `http://localhost:3200` (append `?clean=1` to hide demo banner) |
| WordPress Roofing Site | `http://localhost:8280` |
| WordPress Admin | `http://localhost:8280/wp-admin` (`admin` / `RoofingDemo2026!`) |
| Live Pitch Demo Inspector | `http://localhost:8200/demo` |
| FastAPI OpenAPI Docs | `http://localhost:8200/docs` |

## Migrating the WordPress Demo to a Client Site

1. **Full-site export (All-in-One WP Migration):** Open `http://localhost:8280/wp-admin` → **All-in-One WP Migration → Export → Export to File** (`.wpress`), then import on the client's WordPress host.
2. **Plugin + Theme upload:** Upload `dist/lonestar-roofing-theme.zip` and `dist/roofing-lead-automation-plugin.zip` to any existing client WordPress site.
3. **Re-brand in 2 minutes:** In WordPress Admin → **Settings → Roofing Lead Automation**, update Business Name, Phone, Service Area, Tenant Slug, and point **FastAPI Backend URL** to your hosted backend (e.g., Render/Railway/VPS), then uncheck *Show Sales Demo Banner*.

## Going Live with Real SMS, Email, and Google Sheets

Edit `.env` and set:
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` (after A2P 10DLC registration)
- `RESEND_API_KEY`, `RESEND_FROM_EMAIL`
- `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEET_ID`

When these keys are blank, everything runs in **local sandbox mode** and displays live in `http://localhost:8200/demo`.
