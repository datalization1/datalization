#!/usr/bin/env bash
# Wöchentlicher Akquise-Lauf (Mittwoch 06:00 via launchd).
# Odoo-Push wieder AKTIV (24.11.2026): API läuft auf Standard-Tarif weiter (Test).
# Kette im Command `weekly_run`: Pull → Anreicherung → Odoo-Push/Tag/Sync →
#   Mail-/Brief-Charge → FC-Report (+Mail) → Digest.
# Falls Odoo die API (evtl. zur Verlängerung) sperrt: `--no-odoo` wieder anhängen.
# Knöpfe aus der .env: SHAB_DAYS, SHAB_REENRICH_DAYS, FC_REPORT_EMAIL.
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source .venv/bin/activate

python manage.py weekly_run --no-odoo   # Leads nur lokal (seit 21.12.2026), nicht mehr nach Odoo
