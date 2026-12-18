#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

CMD="${1:-up}"

ensure_env() {
  if [[ ! -f .env ]]; then
    echo "[starter] Creating .env from .env.example..."
    cp .env.example .env
  fi
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
}

wait_for_http() {
  local name="$1"
  local url="$2"
  local retries="${3:-45}"
  echo -n "[starter] Waiting for ${name} (${url})"
  for _ in $(seq 1 "$retries"); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo " -> READY"
      return 0
    fi
    echo -n "."
    sleep 2
  done
  echo " -> TIMED OUT"
  return 1
}

package_wp_zips() {
  mkdir -p dist
  python3 - <<'PY'
import os, zipfile

def zip_dir(src_dir, zip_path, root_folder_name):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(src_dir):
            for fname in files:
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, src_dir)
                zf.write(full, os.path.join(root_folder_name, rel))

zip_dir("wordpress/themes/lonestar-roofing", "dist/lonestar-roofing-theme.zip", "lonestar-roofing")
zip_dir("wordpress/plugins/roofing-lead-automation", "dist/roofing-lead-automation-plugin.zip", "roofing-lead-automation")
print("[starter] Packaged dist/lonestar-roofing-theme.zip and dist/roofing-lead-automation-plugin.zip")
PY
}

print_summary() {
  echo ""
  echo "=================================================================="
  echo "  Lone Star Roofing — Lead Automation Demo is LIVE"
  echo "=================================================================="
  echo "  1) Standalone Local Site : http://localhost:${WEB_PORT:-3200}"
  echo "  2) WordPress Site        : http://localhost:${WP_PORT:-8280}"
  echo "  3) WordPress Admin       : http://localhost:${WP_PORT:-8280}/wp-admin"
  echo "       Username            : ${WP_ADMIN_USER:-admin}"
  echo "       Password            : ${WP_ADMIN_PASS:-RoofingDemo2026!}"
  echo "  4) Live Demo Inspector   : http://localhost:${BACKEND_PORT:-8200}/demo"
  echo "  5) FastAPI Swagger Docs  : http://localhost:${BACKEND_PORT:-8200}/docs"
  echo "  6) PostgreSQL            : 127.0.0.1:${POSTGRES_HOST_PORT:-5445}"
  echo "=================================================================="
  echo "  WP Migration: Open WP Admin -> All-in-One WP Migration -> Export"
  echo "  Or upload dist/*.zip to any existing WordPress site."
  echo "=================================================================="
  echo ""
}

case "$CMD" in
  up)
    ensure_env
    echo "[starter] Building and starting services..."
    docker compose up -d --build postgres backend web wp-db wordpress
    wait_for_http "FastAPI Backend" "http://127.0.0.1:${BACKEND_PORT:-8200}/health" 45
    wait_for_http "Standalone Web" "http://127.0.0.1:${WEB_PORT:-3200}/" 30
    wait_for_http "WordPress Apache" "http://127.0.0.1:${WP_PORT:-8280}/" 45
    echo "[starter] Provisioning WordPress theme, plugin, legal pages, and migration tool..."
    docker compose --profile provision run --rm wp-cli
    package_wp_zips
    print_summary
    ;;

  down)
    ensure_env
    docker compose --profile provision down
    echo "[starter] All services stopped."
    ;;

  status)
    ensure_env
    docker compose ps
    ;;

  logs)
    ensure_env
    docker compose logs -f --tail=100
    ;;

  package-wp)
    package_wp_zips
    ;;

  test)
    ensure_env
    echo "[starter] 1/3 Running FastAPI pytest suite inside backend container..."
    docker compose exec -T backend pytest -v

    echo "[starter] 2/3 Smoke-testing Standalone -> FastAPI lead submission..."
    curl -fsS -X POST "http://127.0.0.1:${BACKEND_PORT:-8200}/api/v1/leads" \
      -H "Content-Type: application/json" \
      -d '{"full_name":"Smoke Standalone","phone":"5125550101","email":"smoke1@example.com","job_type":"Roof Replacement","zip_code":"75201","sms_transactional_consent":true,"source":"standalone"}' \
      | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='New' and d['id']; print('  OK standalone lead:', d['id'])"

    echo "[starter] 3/3 Smoke-testing WordPress REST plugin -> FastAPI lead submission..."
    curl -fsS -X POST "http://127.0.0.1:${WP_PORT:-8280}/wp-json/rla/v1/submit" \
      -H "Content-Type: application/json" \
      -d '{"full_name":"Smoke WordPress","phone":"5125550102","email":"smoke2@example.com","job_type":"Leak Repair","zip_code":"78701","sms_transactional_consent":true}' \
      | python3 -c "import sys,json; d=json.load(sys.stdin); assert d.get('ok') is True and d.get('id'); print('  OK wordpress lead:', d['id'], 'sync:', d.get('sheets_sync_status'))"

    echo "[starter] All automated and live end-to-end tests PASSED!"
    ;;

  *)
    echo "Usage: ./starter.sh {up|down|status|logs|test|package-wp}"
    exit 1
    ;;
esac
