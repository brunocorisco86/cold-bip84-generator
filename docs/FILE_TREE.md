# 🌳 Árvore de Arquivos — bip84-offline-vault

> Estrutura-alvo do repositório. Pastas marcadas com `.gitkeep` serão preenchidas ao longo dos sprints do [ROADMAP](../ROADMAP.md).

```text
bip84-offline-vault/
├── .github/
│   ├── FUNDING.yml                  # Configuração nativa do botão Sponsor/Donate no GitHub
│   └── workflows/
│       └── ci-acceptance.yml        # Pipeline CI rodando pytest e validação SHA-256
├── .agents/                         # Agentes, regras, skills e workflows por fase
├── docs/
│   ├── adr/                         # Architecture Decision Records
│   ├── CREDITS.md                   # Dedicatória a Ian Coleman
│   ├── FILE_TREE.md                 # Este documento
│   ├── IDEA.md                      # Documento original de ideação
│   ├── ACCEPTANCE_CRITERIA.md       # Critérios de aceite em formato BDD (CA-01 a CA-06)
│   ├── AUDIT_CHECKLIST.md           # Roteiro de auditoria técnica e Disaster Recovery
│   ├── FUNDING_AND_DONATIONS.md     # Estratégia não-custodial de doações e privacidade
│   ├── SPEC.md                      # Especificação técnica completa (BIP84 + Linux Air-Gap)
│   └── UI_GUIDELINES.md             # Wireframe, paleta de cores e regras de UX
├── packaging/
│   ├── appimage/
│   │   ├── AppRun                   # Ponto de entrada executável do AppImage
│   │   ├── bip84-vault.desktop      # Atalho padrão Freedesktop
│   │   └── build_appimage.sh        # Script automatizado para empacotar o .AppImage
│   └── flatpak/
│       └── io.github.seuuser.Bip84Vault.yml  # Manifesto Flatpak (sem --share=network)
├── src/
│   └── bip84_vault/
│       ├── __init__.py
│       ├── main.py                  # Ponto de entrada da aplicação GUI
│       ├── crypto_engine.py         # Derivação BIP39/BIP84, Fingerprint, zpub e índices 0001-2048
│       ├── network_guard.py         # Controle Linux Air-Gap (nmcli, rfkill, /sys/class/net)
│       ├── memory_sanitizer.py      # Limpeza de buffers RAM e clipboard (Interlock)
│       ├── exporter.py              # Geração dos pacotes Cold (HTML) e Watch-Only (JSON/QR)
│       ├── ui_main.py               # Interface gráfica principal (Tkinter Dark Mode)
│       └── assets/
│           ├── bip39_english.txt    # Wordlist oficial (SHA-256: 2f5eed53...)
│           └── icon.png             # Ícone da aplicação (256x256)
├── scripts/
│   └── verify_wordlist.sh           # Verifica SHA-256 da wordlist BIP39
├── templates/
│   ├── cold_backup_sheet.html       # Template HTML/CSS para impressão da ficha da carteira
│   └── bip39_wordlist_a4.html       # Template HTML/CSS em 8 colunas (0001-2048) para folha A4
├── tests/
│   ├── __init__.py
│   └── test_acceptance_bip84.py     # Suíte pytest validando vetores Ian Coleman e regras de segurança
├── vendor/
│   └── iancoleman-bip39/            # Submódulo: oráculo de referência (commit fixado)
├── .gitignore                       # Proteção estrita contra commit de seeds, JSONs e builds
├── AGENTS.md                        # Regras para agentes de IA e colaboradores
├── BACKLOG.md                       # Itens de trabalho rastreáveis (BL-xxx)
├── ROADMAP.md                       # Planejamento em 4 sprints semanais
├── LICENSE                          # Licença MIT
├── README.md                        # Visão geral, instalação, uso offline e dedicatória a Ian Coleman
└── pyproject.toml                   # Metadados e dependências (embit, qrcode, Pillow; lock por hash no S4)
```
