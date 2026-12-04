# Auditoria de Hardware — Sprint 2 (BL-207 / AUDIT §3)

- **Equipamento:** Notebook `asus-x415-mint` (Linux Kernel `7.0.0-44-generic` + NetworkManager + `rfkill`)
- **Data:** 2026-12-03T21:15:26-03:00
- **Script reproduzível:** [`scripts/verify_bl207.sh`](../../scripts/verify_bl207.sh) (log gerado em `/tmp/bl207_audit.log`)
- **Status:** ✅ executado e validado

## Evidências Coletadas ([AUDIT_CHECKLIST.md §3](../AUDIT_CHECKLIST.md#3-auditoria-de-isolamento-e-segurança-operacional-linux))

1. **Estado inicial (Online):**
   - `get_state()`: `NetworkState(online=True, active_interfaces=['br-1c13c373f77b', 'veth4358c92', 'wlo1'], nm_networking='enabled', radios_blocked=False)`
   - `nmcli networking`: `enabled`
   - `rfkill list`: `hci0`, `asus-wlan`, `asus-bluetooth`, `phy0` com `Soft blocked: no`, `Hard blocked: no`
   - `ip -br addr`: `wlo1 UP` com IPv4/IPv6 roteável

2. **Ativação do Air-Gap (`go_offline()`):**
   - `nmcli networking`: `disabled`
   - `rfkill list`: todos os 4 dispositivos (`hci0`, `asus-wlan`, `asus-bluetooth`, `phy0`) com `Soft blocked: yes`
   - `ip -br addr`: `wlo1 DOWN` (sem IP roteável nas interfaces físicas)
   - `get_state()`: `nm_networking='disabled'`, `radios_blocked=True`, `wlo1` removida de `active_interfaces`
   - **Observação operacional (*fail-closed*):** interfaces virtuais locais de Docker (`br-1c13c373f77b`, `veth4358c92`) permaneceram `UP` no kernel e mantiveram `online=True` em `get_state()` — comportamento conservador esperado quando há bridges/containers ativos no host.

3. **Interlock & Reconexão (`go_online(session)`):**
   - `before_wipe_has_secrets: True` → `after_wipe_has_secrets: False` (sessão zerada antes de religar)
   - `nmcli networking`: `enabled`
   - `rfkill list`: todos os 4 dispositivos restaurados para `Soft blocked: no`
