---
name: commit-conventions
description: Padrão Conventional Commits, escopos do projeto e verificações obrigatórias antes de commitar.
trigger: always_on
---

# Convenções de Commit e Qualidade

1. **Formato Conventional Commits:**
   `<tipo>(<escopo>): <resumo no imperativo em inglês ou português consistente>`
   - **Tipos permitidos:** `feat`, `fix`, `docs`, `test`, `refactor`, `build`, `ci`, `chore`, `security`.
   - **Escopos sugeridos:** `crypto`, `airgap`, `sanitizer`, `ui`, `export`, `packaging`, `agents`, `vendor`, `deps`, `git`.
   - Referencie o item do backlog ou critério de aceite no corpo quando aplicável (ex.: `Refs: BL-103, CA-01`).

2. **Checklist Pré-Commit Obrigatório:**
   - `.venv/bin/ruff format --check src tests`
   - `.venv/bin/ruff check src tests`
   - `bash scripts/verify_wordlist.sh --allow-missing`
   - `.venv/bin/pytest -q`
   - `git status --short` (confirmar que nenhum arquivo de `exports/` ou segredo foi incluído).

3. **Sem Push Automático:**
   - O repositório permanece **100% local** até concluir o gate de auditoria do Sprint 4 (`v0.1.0`). Nunca adicione remotos ou execute `git push` sem solicitação explícita do usuário.
