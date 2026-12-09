# Changelog — SeedAegis (`bip84-offline-vault`)

Formato baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [SemVer](https://semver.org/lang/pt-BR/).

## [0.4.1] - 2026-12-08

### Added
- **Indicador Global Persistente de Status Air-Gap (`AirGapIndicator` no `HeaderBar`):**
  - Pill luminoso fixo ao lado da marca **SeedAegis** no `Adw.HeaderBar`, visível em **todas as abas/seções** do aplicativo (`Cofre BIP84`, `Recuperar & Auditar`, `Gravar em USB` e `Auditoria Quântica`).
  - LED circular com brilho + texto aceso ao lado refletindo em tempo real os 3 estados da conexão: **verde (`AIR-GAPPED`)** quando offline, **vermelho (`ONLINE`)** com rede ativa e **âmbar (`ONLINE · SIM`)** em modo simulação, com tooltip detalhando as interfaces ativas.
  - Lógica headless testável em `VaultState.airgap_indicator_status()`, traduções completas nos 5 idiomas (`en`, `pt_BR`, `es`, `ru`, `zh_CN`), cobertura em `tests/test_ui_state.py` e documentação atualizada em `docs/UI_GUIDELINES.md`, `README.md` e `README.pt-BR.md`.

## [0.4.0] - 2026-12-08

### Added
- **Sprint 19 — 4ª Aba: Auditoria de Exposição Quântica & Reuso de Endereços (`BL-1901`..`BL-1907`):**
  - **Derivação pública `zpub` em stdlib pura (`crypto_engine.py`):** `parse_zpub()`, `derive_addresses_from_zpub()` e `derive_zpub_addresses_with_metrics()` validando versão SLIP-132 (`0x04b24746`) e rejeitando chaves privadas (`xprv`/`zprv`).
  - **Motor offline `quantum_audit.py`:** classificação nos 4 estados (`CRITICAL`, `EXPOSED_EMPTY`, `PROTECTED`, `VIRGIN`), contagem de UTXOs ativos (`utxo_count`), nota de higiene quântica (`0–100`), `%` do saldo exposto, suporte a arquivos plain e `.gpg` (AES-256), guarda anti-vazamento e plano de migração para endereços virgens.
  - **Saúde da Entropia da `zpub` (`wallet_metrics.py`):** cálculo público M5 (NAF) + M6 (Dispersão no grupo `E(Fp)`) e estatísticas dos `50 + 50` endereços derivados (ajustável de `10` a `500` por ramo).
  - **Ponte Online Separada (Zero Rede preservado em `src/bip84_vault/`):** utilitário CLI [`tools/seedaegis-watch-fetch.py`](tools/seedaegis-watch-fetch.py) (com suporte a nó Esplora próprio, fallback automático `mempool.space` → `blockstream.info`, `--tor`, `--encrypt-gpg`, e modo streaming `--max-per-branch` / `--empty-stop 3` / `--stream`) e página estática client-side [`site/quantum/index.html`](site/quantum/index.html).
  - **UI GTK4 Interativa (`quantum_audit_view.py` + `window.py`):** tarja vermelha persistente (`.hot-area-bar`), trava obrigatória de RAM exigindo digitar `BITCOIN` quando há carteira ativa em memória, confirmação de ciência na primeira entrada, consulta 1-a-1 com destaque em negrito, auto-scroll, LED piscante, barra de progresso finita, badges visuais `MAIN 0/*` vs `CHANGE 1/*`, saldos em BTC + sats + UTXOs e suporte completo nos 5 idiomas.
  - **Relatório ELI5 & Documentação:** `export_quantum_audit_report()` (`quantum_audit_<fp>.html` ou `.html.gpg`), guia [`docs/QUANTUM_AUDIT_ELI5.md`](docs/QUANTUM_AUDIT_ELI5.md), especificação [`docs/ui/quantum_audit_spec.json`](docs/ui/quantum_audit_spec.json), screenshot `06_Quantum_Risk_Audit.png`, `README.md` refatorado e suíte [`tests/test_quantum_audit.py`](tests/test_quantum_audit.py).

## [0.3.0] - 2026-12-07

### Added
- **Sprint 13 (Nova UI GTK4 + libadwaita, branch `feat/ui-gtk4-libadwaita`):** Migração modular da interface para **GTK 4.14 + libadwaita 1.5** ([ADR-0003](docs/adr/0003-ui-framework-gtk4-libadwaita.md)), máquina de estados headless (`ui/state.py`), Gráfico Radar vetorial em Cairo (`ui/widgets/radar_canvas.py`), Stepper Poka-Yoke `1→4`, confirmação destrutiva digitando `BITCOIN` no wipe/fechamento, bloco de Seed Numbers separados por espaço com cópia em 1 clique no Cold HTML e UI, manifesto Flatpak sem `--share=network`, e identidade visual **SeedAegis**.
- **Sprint 14 (Configurações ⚙ & Internacionalização `en`, `pt_BR`, `es`, `zh_CN`, `ru`):** Motor `i18n.py` com persistência XDG (`settings.json`), `Adw.PreferencesDialog`, catálogos 100% paritários em 5 idiomas (incluindo Chinês Simplificado e Russo/Cirílico), artefatos HTML (Cold Sheet, Wordlist A4, Relatório ELI5, Manual de Punção em Metal e Playbook de Recuperação) multi-idioma com fallback CJK, skill `.agents/skills/i18n-locales/SKILL.md` e suíte `tests/test_i18n.py`.
- **Sprint 15 (Nova Aba: Gravar em USB / Disco Removível):** Módulo `usb_writer.py` com detecção estrita de mídias removíveis via `/sys/block` + `lsblk` (nunca expõe discos de sistema/raiz), indicação de volume vazio vs ocupado, montagem via `udisksctl` e gravação não-destrutiva de 1 a 10 cópias de fallback (`copy_01_...`…`copy_N_...` + `CHECKSUMS.sha256`) em subpasta com timestamp discreto (`backup_YYYYMMDD_HHMMSS`), com `os.fsync()` e verificação SHA-256 pós-gravação.
- **Sprint 16 (Branding, Landing Page & Flathub `tech.brunoconter.SeedAegis`):** App-ID oficial `tech.brunoconter.SeedAegis`, `README.md` em inglês + `README.pt-BR.md`, landing page estática ultraleve em `site/` para `https://brunoconter.tech/SeedAegis`, AppStream MetaInfo (`tech.brunoconter.SeedAegis.metainfo.xml`) e manifesto Flatpak pronto para o Flathub.

## [0.2.0] - 2026-12-06

### Added
- **Sprints 8–10 (Auditoria Matemática, Gráfico Radar & Relatório ELI5):** Módulo `wallet_metrics.py` com 6 métricas (Rényi $H_2$/Monobit, Runs/Autocorrelação, Dispersão BIP39, Margem de Bordas `secp256k1`, Densidade NAF/Hamming e Dispersão KS nos 100 primeiros endereços), gráfico radar hexagonal em `ui_radar.py`, banner de saúde com recomendações, tabela mnemônica em Markdown GFM, chaves públicas comprimidas (`Address.pubkey`), botões de copiar texto/tabela, pop-up ELI5 e relatório `entropy_report_<fp>.html`.
- **Sprint 11 (Entropia Multimodal Air-Gapped):** Remoção de `ssid`/`nmcli` para abertura instantânea via leitura direta de `/sys` e `/proc` (`mac_address`, `firmware`, `processor`, `memory`, `cpu_temp`) e catálogo expandido (`multimodal_catalog.py`) com 31 categorias em 6 abas temáticas + presets.
- **Sprint 12 & Pacote Completo Air-Gapped:** Rasterizador PNG stdlib (`_png_canvas.py`), mapa visual de dispersão BIP39 `64×32` (`seed_constellation_<fp>.png`), `bitcoin.pdf` embarcado (`SHA-256` validado), manual de punção em metal (`metal_punch_guide_<fp>.html`), playbook de recuperação (`recovery_playbook_<fp>.html`), `descriptor_<fp>.txt`, `seed_qr_<fp>.png`, `bip84_spec_summary.txt`, `CHECKSUMS.sha256` e modal de doações (**💛 Doar**) com Bitcoin On-Chain, Lightning e Liquid.

## [0.1.0] - 2026-12-03

### Added
- **BL-407 (Release `v0.1.0`):** Bump de versão para `0.1.0` (`pyproject.toml`, `bip84_vault.__version__`), consolidação do `CHANGELOG.md` e atualização do `README.md`.
- **BL-406 (AUDIT §4–5):** Validação cruzada de Watch-Only (`zpub`) e recuperação BIP39 + passphrase no Electrum registrada em `docs/audit/S4-recovery-watchonly.md`.
- **BL-403, BL-404, BL-405 (Sprint 4):** Scripts/arquivos de empacotamento AppImage (`packaging/appimage/`), manifesto Flatpak sem `--share=network` (`packaging/flatpak/org.zerotrustblock.Bip84Vault.yml`) e relatório de auditoria cruzada com o oráculo Ian Coleman (`docs/audit/S4-oracle.md`).
- **BL-401 (AUDIT §1):** Auditoria estática completa (AST, Ruff `--select S`, `shell=False` e SHA-256 da wordlist) registrada em `docs/audit/S4-static.md` (`0` violações, `43 passed`).
- **UX & Auditoria de Pacote (pós-S3):** Seletor de pasta padrão (`~/Downloads` + `⚙ Pasta Padrão`), exportação de pacote completo (`cold_bundle_<fp>.zip` ou `.tar.gz.gpg` AES-256), auditoria de arquivos/pacotes na GUI (`audit_exported_artifact()`) e ícone `airgap_vault_icon.svg` / `.png`.
- **BL-301, BL-302, BL-303 (modal), BL-308, BL-309 (UI):** Interface desktop Tkinter Dark Mode em 4 zonas (`ui_main.py`) com banner Air-Gap em tempo real, entropia híbrida, QR Code da `zpub`, modal de sanidade (3 posições), aba de recuperação inversa `0001–2048` e interlock ao religar a rede.
- **BL-303..BL-307 (CA-04, CA-05, CA-06):** Validação de transcrição em `backup_check.py` (`challenge_positions`, `verify_answers`), exportação Cold/Watch-Only em `exporter.py` (`export_cold_backup`, `render_wordlist_a4`, `build_watch_only_payload`, `export_watch_only_json`) e teste anti-vazamento (`42 passed, 0 xfailed`).
- **BL-207 (AUDIT §3):** Script `scripts/verify_bl207.sh` e evidência física registrada em `docs/audit/S2-hardware-airgap.md` no host `asus-x415-mint` (`nmcli`, `rfkill`, `wlo1 DOWN` e interlock `SecretSession`).
- **BL-206 / BL-207 (Sprint 2):** Regra Polkit opcional em `packaging/polkit/90-bip84-vault-network.rules`, seção de permissões no `README.md` e roteiro de evidência física em `docs/audit/S2-hardware-airgap.md`.
- **BL-201..BL-205 (CA-03):** Módulo `network_guard.py` (`get_state`, `go_offline`, `go_online` com interlock, `generation_allowed`, fallback `pkexec`) e `memory_sanitizer.py` (`SecretSession` com `bytearray` zerado em `wipe()`, `clear_clipboard()` e `ADR-0002`).
- **Sprint 1 Review (QA & Security Audit):** Cobertura 100% dos branches defensivos de `crypto_engine.py` (`test_s1_qa_defensive_branches_and_edge_cases`) e relatório formal de revisão/auditoria da Sprint 1 em `docs/audit/S1-review.md` (`31 passed, 6 xfailed`).
- **BL-109 (CA-01/CA-02):** Guarda de qualidade de entropia (`crypto_engine.check_entropy_health()`, `WeakEntropyError`) e garantia de 100% de palavras únicas (sem códigos `0001–2048` duplicados) em `generate_mnemonic()` para carteiras de 12 e 24 palavras, com demonstração ao vivo no CLI `--demo`.
- **BL-108:** CLI seguro de demonstração (`python -m bip84_vault.crypto_engine --demo`) que imprime a tabela dual e derivação BIP84 do vetor público oficial e bloqueia argumentos externos.
- **BL-107 (CA-01/CA-02):** Suíte parametrizada com 10 vetores públicos BIP39/BIP84 (12 e 24 palavras, sem passphrase, com `"TREZOR"` e com Unicode `NFKD`) em `tests/vectors/iancoleman_bip84.json`.
- **BL-106 (CA-02):** Recuperação inversa em `crypto_engine.mnemonic_from_indices()` aceitando inteiros (`1..2048`) ou strings formatadas (`"0001".."2048"`), com validação estrita de faixa e checksum BIP39.
- **BL-105 (CA-02):** Conversão para tabela dual em `crypto_engine.word_indices()` com posição (`1..24`), palavra BIP39, índice comercial 1-based (`0001..2048`), índice técnico 0-based (`0000..2047`) e representação binária de 11 bits (`00000000000..11111111111`).
- **BL-104 (CA-01):** Suporte completo a BIP39 Passphrase ("25ª palavra") em `crypto_engine.derive_bip84()` com normalização Unicode `NFKD`, isolamento de segredo fora de `WalletInfo` e validação contra o vetor oficial `"TREZOR"` (`b4e3f5ed`, `bc1qv5rmq0kt9yz3pm36wvzct7p3x6mtgehjul0feu`).
- **BL-103 (CA-01):** Derivação determinística BIP84 (`m/84'/0'/0'`) em `crypto_engine.derive_bip84()` calculando Master Fingerprint (`73c5da0a`), `zpub` (SLIP-132), `xpub`, Output Descriptor (`wpkh([fp/84'/0'/0']xpub/0/*)`) e endereços Native SegWit Bech32 (`bc1q...`) validados contra o oráculo Ian Coleman.
- **BL-102 (CA-01):** Geração de mnemônicos BIP39 de 12 (128 bits) e 24 palavras (256 bits) via CSPRNG (`secrets.token_bytes`), suporte a entropia híbrida via SHA-256 (`extra_entropy`), `entropy_to_mnemonic()` e `validate_mnemonic()` com verificação de checksum BIP39.
- **BL-101 (CA-02):** Wordlist oficial BIP39 em inglês (`src/bip84_vault/assets/bip39_english.txt`) extraída do oráculo Ian Coleman e validada por SHA-256 (`2f5eed53...`) em `crypto_engine.load_wordlist()`.
- S0 Bootstrap: repositório git local, documentação de ideação organizada em `docs/`.
- Oráculo `iancoleman/bip39` como submódulo fixado em `de71c22` (v0.5.6).
- Esqueleto do pacote `bip84_vault` e suíte de aceitação CA-01…CA-06 (`xfail`) com guardas de política (sem imports de rede ou `random`).
- ROADMAP de 4 sprints, BACKLOG rastreável e ADR-0001.
- Agentes, regras, skills e workflows em `.agents/`.

### Security
- `.gitignore` endurecido contra vazamento de artefatos exportados e chaves.
