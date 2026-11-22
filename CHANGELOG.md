# Changelog

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [Unreleased]

### Added
- S0 Bootstrap: repositório git local, documentação de ideação organizada em `docs/`.
- Oráculo `iancoleman/bip39` como submódulo fixado em `de71c22` (v0.5.6).
- Esqueleto do pacote `bip84_vault` e suíte de aceitação CA-01…CA-06 (`xfail`) com guardas de política (sem imports de rede ou `random`).
- ROADMAP de 4 sprints, BACKLOG rastreável e ADR-0001.
- Agentes, regras, skills e workflows em `.agents/`.

### Security
- `.gitignore` endurecido contra vazamento de artefatos exportados e chaves.
