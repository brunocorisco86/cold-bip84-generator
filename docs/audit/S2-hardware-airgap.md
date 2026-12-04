# Auditoria de Hardware — Sprint 2 (BL-207 / AUDIT §3)

- **Equipamento:** Notebook ASUS X415 (Linux + NetworkManager + `rfkill`)
- **Data:** *(preencher após execução manual)*
- **Status:** ☐ pendente de execução física pelo operador

## Roteiro de Execução ([AUDIT_CHECKLIST.md §3](../AUDIT_CHECKLIST.md#3-auditoria-de-isolamento-e-segurança-operacional-linux))

1. **Estado inicial (Online):**
   ```bash
   .venv/bin/python -c "from bip84_vault.network_guard import get_state; print(get_state())"
   ```
   - [ ] `online=True`, interface ativa listada (`wlan0` / `enp...`), `nm_networking='enabled'`.

2. **Ativar Air-Gap (`go_offline()`):**
   ```bash
   .venv/bin/python -c "from bip84_vault.network_guard import go_offline; print(go_offline())"
   nmcli networking && rfkill list && ip -br addr
   ```
   - [ ] `nmcli networking` retorna `disabled`.
   - [ ] `rfkill list` mostra `Soft blocked: yes`.
   - [ ] `ip -br addr` sem IP roteável nas interfaces físicas.
   - [ ] `get_state().online` retorna `False`.

3. **Interlock & Reconexão (`go_online(session)`):**
   ```bash
   .venv/bin/python -c "
   from bip84_vault.memory_sanitizer import SecretSession
   from bip84_vault.network_guard import go_online
   s = SecretSession()
   s.load('abandon ' * 11 + 'about', 'TREZOR')
   print('before:', s.has_secrets)
   state = go_online(s)
   print('after wipe:', s.has_secrets, state)
   "
   ```
   - [ ] `s.has_secrets` torna-se `False` antes de religar a rede.
   - [ ] Conectividade restabelecida com sucesso.
