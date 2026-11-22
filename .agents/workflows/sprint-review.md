---
description: Ritual de revisão e fechamento de Sprint (S1 a S4), verificação de critérios de aceite e auditoria de segurança.
---

# Workflow: Revisão de Fim de Sprint (`sprint-review`)

Execute este roteiro ao final de cada sprint semanal definido no `ROADMAP.md`.

## 1. Verificação Automatizada Completa
```bash
.venv/bin/ruff format --check src tests
.venv/bin/ruff check src tests
bash scripts/verify_wordlist.sh
.venv/bin/pytest -ra -v
```

## 2. Checagem de Critérios de Aceite por Sprint
- **Fim do S1:** `test_ca01_*` e `test_ca02_*` devem estar **PASSED** (sem `xfail`).
- **Fim do S2:** `test_ca03_*` devem estar **PASSED** (sem `xfail`).
- **Fim do S3:** `test_ca04_*`, `test_ca05_*` e `test_ca06_*` devem estar **PASSED** (zero `xfail` em toda a suíte).
- **Fim do S4:** Todos os itens de `docs/AUDIT_CHECKLIST.md` verificados e AppImage gerado.

## 3. Auditoria de Segurança do Sprint (`security-auditor`)
```bash
# 1. Confirmar ausência de imports de rede ou RNG fraco em src/
grep -rnE "import (socket|requests|urllib|http|random)" src/ || echo "✅ Limpo"

# 2. Confirmar que nenhum artefato sensível está rastreado no git
git ls-files | grep -E "exports/|cold_backup|watch_only|\.(seed|mnemonic|zprv|xprv|wif)$" || echo "✅ Sem artefatos sensíveis"
```

## 4. Atualização de Planejamento
1. Conferir se todos os itens concluídos estão marcados como `✅ done` em `BACKLOG.md`.
2. Consolidar as notas da semana em `CHANGELOG.md`.
3. Criar commit `docs(roadmap): complete sprint Sx review`.
