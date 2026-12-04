#!/usr/bin/env bash
set -uo pipefail

LOG_FILE="${1:-/tmp/bl207_audit.log}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${ROOT_DIR}/.venv/bin/python"

exec > >(tee "$LOG_FILE") 2>&1

echo "=== BL-207 Hardware Air-Gap Audit ($(date -Iseconds)) ==="
echo "Host: $(uname -n) | Kernel: $(uname -r)"

echo ""
echo "--- [PASSO 1] Estado inicial (Online) ---"
PYTHONPATH="${ROOT_DIR}/src" "$PY" -c "from bip84_vault.network_guard import get_state; print('get_state:', get_state())"
echo "nmcli networking: $(nmcli networking 2>&1 || true)"
rfkill list 2>&1 || true
ip -br addr 2>&1 || true

echo ""
echo "--- [PASSO 2] Ativando Air-Gap (go_offline) ---"
PYTHONPATH="${ROOT_DIR}/src" "$PY" -c "from bip84_vault.network_guard import go_offline; print('go_offline:', go_offline())"
sleep 1
echo "nmcli networking: $(nmcli networking 2>&1 || true)"
rfkill list 2>&1 || true
ip -br addr 2>&1 || true

echo ""
echo "--- [PASSO 3] Interlock + Reconexão (go_online) ---"
PYTHONPATH="${ROOT_DIR}/src" "$PY" -c "
from bip84_vault.memory_sanitizer import SecretSession
from bip84_vault.network_guard import go_online
s = SecretSession()
s.load('abandon ' * 11 + 'about', 'TREZOR')
print('before_wipe_has_secrets:', s.has_secrets)
state = go_online(s)
print('after_wipe_has_secrets:', s.has_secrets)
print('go_online:', state)
"
sleep 4
echo "nmcli networking: $(nmcli networking 2>&1 || true)"
rfkill list 2>&1 || true
ip -br addr 2>&1 || true

echo ""
echo "=== Fim da auditoria BL-207 (log em: $LOG_FILE) ==="
