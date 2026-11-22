---
name: sprint-workflow
description: "Use esta skill ao iniciar, desenvolver ou concluir um item BL-xxx do BACKLOG.md durante os sprints S1 a S4."
---

# Skill: Fluxo de Execução de Item do Backlog (`sprint-workflow`)

Siga este procedimento passo a passo sempre que trabalhar em um item `BL-xxx` do [BACKLOG.md](../../../BACKLOG.md).

## Passo 1 — Seleção e Preparação
1. Leia a definição do item `BL-xxx` em `BACKLOG.md` e o critério `CA-0x` correspondente em `docs/ACCEPTANCE_CRITERIA.md`.
2. Marque o status do item como `🔄 doing` em `BACKLOG.md`.
3. Identifique o agente responsável pelo módulo (ver `AGENTS.md`).

## Passo 2 — Implementação Orientada aos Testes de Aceitação
1. Localize o(s) teste(s) correspondente(s) em `tests/test_acceptance_bip84.py` marcados com `@todo` (`pytest.mark.xfail(raises=NotImplementedError)`).
2. Implemente a função/classe no módulo de `src/bip84_vault/` substituindo `raise NotImplementedError("BL-xxx")`.
3. Remova o decorador `@todo` do teste de aceitação correspondente e adicione testes unitários complementares (casos de borda e erros).

## Passo 3 — Verificação Rigorosa
Execute em um único comando:

```bash
.venv/bin/ruff format --check src tests && \
.venv/bin/ruff check src tests && \
bash scripts/verify_wordlist.sh --allow-missing && \
.venv/bin/pytest -q
```

- Como `xfail_strict = true` está ativo no `pyproject.toml`, qualquer teste que passar enquanto ainda tiver `@todo` falhará com `XPASS(strict)` — obrigando a remoção consciente do `@todo`.
- Confirme que `test_policy_no_network_or_weak_rng_imports` continua passando.

## Passo 4 — Fechamento do Item
1. Atualize o item em `BACKLOG.md` para `✅ done`.
2. Registre a entrega na seção `[Unreleased]` do `CHANGELOG.md`.
3. Faça um commit atômico no padrão Conventional Commits:
   `feat(<escopo>): <descrição> (BL-xxx)`
