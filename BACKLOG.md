# 📋 BACKLOG — SeedAegis (`bip84-offline-vault`)

> Legenda de status: `☐ todo` · `🔄 doing` · `✅ done` · `⛔ blocked`
> Prioridade: **P0** (bloqueia release) · **P1** (necessário no mês) · **P2** (stretch)
> Estimativa em dias ideais (d). Capacidade assumida: ~5d por sprint.
> Fluxo de trabalho: skill [`sprint-workflow`](.agents/skills/sprint-workflow/SKILL.md).

## Resumo

| Sprint | Itens | Soma | CAs |
|---|---|---|---|
| S1 | BL-101 … BL-109 | 6,0d | CA-01, CA-02 |
| S2 | BL-201 … BL-207 | 5,0d | CA-03 |
| S3 | BL-301 … BL-309 | 6,0d | CA-04, CA-05, CA-06 |
| S4 | BL-401 … BL-409 | 5,5d (+1d stretch) | AUDIT_CHECKLIST |

---

## S1 — Motor Criptográfico (23/11 → 29/11)

### BL-101 — Wordlist oficial embarcada + verificação SHA-256
- **P0** · 0,5d · `crypto-engineer` · **CA-02**
- Obter `english.txt` de `bitcoin/bips` e cruzar com `vendor/iancoleman-bip39/src/js/wordlist_english.js`; salvar em `src/bip84_vault/assets/bip39_english.txt`.
- Implementar `load_wordlist()` validando hash `2f5eed53…` e 2048 linhas; falhar alto se divergir.
- **DoD:** `test_ca02_wordlist_sha256` verde · `scripts/verify_wordlist.sh` ✅
- **Status:** ✅ done

### BL-102 — Geração de mnemônico 12/24 via CSPRNG
- **P0** · 0,5d · `crypto-engineer` · **CA-01**
- `secrets.token_bytes(16|32)`; entropia extra opcional misturada via `SHA-256(os_entropy ‖ user_entropy)` truncado.
- **DoD:** testes de tamanho/checksum; nenhuma referência a `random`.
- **Status:** ✅ done

### BL-103 — Derivação BIP84 (fingerprint, zpub, descriptor, endereços)
- **P0** · 1d · `crypto-engineer` · **CA-01**
- `derive_bip84()`: fingerprint mestre, `m/84'/0'/0'`, `zpub` (SLIP-132), `xpub`, descriptor `wpkh([fp/84'/0'/0']xpub/0/*)`, 5 endereços `bc1q...`.
- **DoD:** `test_ca01_bip84_without_passphrase` verde.
- **Status:** ✅ done

### BL-104 — Suporte a BIP39 passphrase
- **P0** · 0,5d · `crypto-engineer` · **CA-01**
- Normalização NFKD; passphrase nunca logada nem retornada em `WalletInfo`.
- **DoD:** `test_ca01_bip84_with_passphrase_trezor` verde.
- **Status:** ✅ done

### BL-105 — Tabela dual (palavra · 1-based · 0-based · binário 11 bits)
- **P0** · 0,5d · `crypto-engineer` · **CA-02**
- **DoD:** `test_ca02_one_based_indices_and_bits` verde; teste de borda `zoo = 2048 = 11111111111`.
- **Status:** ✅ done

### BL-106 — Recuperação inversa a partir de índices `0001–2048`
- **P1** · 0,5d · `crypto-engineer` · **CA-02 / SPEC §4.4**
- Valida checksum; mensagens de erro claras (índice fora da faixa, checksum inválido).
- **DoD:** `test_ca02_recover_from_indices` verde + casos negativos.
- **Status:** ✅ done

### BL-107 — Cruzamento com o oráculo Ian Coleman (vetores extras)
- **P0** · 1d · `crypto-engineer` + `qa-acceptance` · **CA-01**
- Extrair ≥ 10 vetores (12/24 palavras, passphrase ASCII e unicode) do `bip39-standalone.html` offline → `tests/vectors/iancoleman_bip84.json` (somente vetores de teste públicos).
- **DoD:** teste parametrizado verde; procedimento documentado na skill `bip39-oracle`.
- **Status:** ✅ done

### BL-108 — CLI de demonstração/depuração
- **P2** · 0,5d · `crypto-engineer`
- `python -m bip84_vault.crypto_engine --demo` (somente com o vetor de teste; recusa seeds reais via flag).
- **Status:** ✅ done

### BL-109 — Guarda de qualidade de entropia (CSPRNG Health Check) e unicidade de palavras
- **P0** · 0,5d · `crypto-engineer` · **CA-01 / CA-02**
- `check_entropy_health()` bloqueia buffers zerados, constantes, simétricos ou com baixa diversidade de bytes (`WeakEntropyError`).
- `generate_mnemonic()` exige entropia extra não-repetitiva e garante via *rejection sampling* que todas as 12 ou 24 palavras geradas sejam 100% únicas (zero palavras ou códigos `0001–2048` duplicados na mesma carteira).
- **DoD:** `test_bl109_entropy_health_check_and_unique_words` verde + seção de demonstração com 12 palavras distintas no `--demo`.
- **Status:** ✅ done

---

## S2 — Air-Gap Guard & Sanitização (30/11 → 06/12)

### BL-201 — Leitura do estado de rede
- **P0** · 1d · `airgap-engineer` · **CA-03**
- `/sys/class/net/*/operstate` (exceto `lo`), `nmcli networking`, `rfkill list`; tolerante à ausência de NetworkManager.
- **DoD:** testes com `tmp_path` simulando `/sys/class/net` + mock de `_run_cmd`.
- **Status:** ✅ done

### BL-202 — Desligar rede (`nmcli` + `rfkill`, fallback `pkexec`)
- **P0** · 1d · `airgap-engineer` · **CA-03**
- Argumentos fixos, sem `shell=True`; verificar o estado após o comando.
- **Status:** ✅ done

### BL-203 — `SecretSession` + limpeza de clipboard
- **P0** · 1d · `airgap-engineer` · **CA-03**
- Segredos em `bytearray`, `wipe()` sobrescreve com zeros; limpar CLIPBOARD/PRIMARY.
- **DoD:** testes de `wipe()`; ADR-0002 sobre os limites de limpeza de memória em CPython.
- **Status:** ✅ done

### BL-204 — Interlock: religar somente após sanitizar
- **P0** · 0,5d · `airgap-engineer` · **CA-03**
- **DoD:** `test_ca03_interlock_wipes_before_reconnect` verde (ordem: wipe → clipboard → `rfkill unblock` → `nmcli on`).
- **Status:** ✅ done

### BL-205 — Trava de geração + "Modo Teste/Simulação"
- **P0** · 0,5d · `airgap-engineer` · **CA-03**
- **DoD:** `test_ca03_generation_blocked_when_online` verde.
- **Status:** ✅ done

### BL-206 — Regra Polkit e documentação de permissões
- **P1** · 0,5d · `airgap-engineer` + `release-engineer`
- Exemplo `packaging/polkit/` + seção no README.
- **Status:** ✅ done

### BL-207 — Teste manual em hardware (ASUS X415)
- **P1** · 0,5d · `airgap-engineer` · **AUDIT §3**
- Executar o roteiro do AUDIT_CHECKLIST §3 e registrar a evidência em `docs/audit/`.
- **Status:** ✅ done

---

## S3 — Interface, Validação & Exportação (07/12 → 13/12)

### BL-301 — Janela principal em 4 zonas (dark mode, monoespaçada)
- **P0** · 1d · `ui-engineer` · **UI_GUIDELINES §2**
- **Status:** ✅ done

### BL-302 — Banner de rede em tempo real + botões Air-Gap
- **P0** · 0,5d · `ui-engineer` · **CA-03**
- Polling não bloqueante (`after()`), vermelho/verde em tela cheia no topo.
- **Status:** ✅ done

### BL-303 — Tabela dual + modal de sanidade (3 posições)
- **P0** · 1d · `ui-engineer` · **CA-04**
- Implementar `backup_check.py`; botões de exportação desabilitados até validar.
- **DoD:** `test_ca04_challenge_accepts_word_or_index` verde.
- **Status:** ✅ done

### BL-304 — Ficha Cold `cold_backup_<fp>.html`
- **P0** · 1d · `export-engineer` · **CA-05**
- Template `templates/cold_backup_sheet.html`, CSS de impressão, passphrase como SIM/NÃO.
- **DoD:** `test_ca05_cold_backup_never_prints_passphrase` verde.
- **Status:** ✅ done

### BL-305 — Wordlist A4 em 8 colunas
- **P0** · 0,5d · `export-engineer` · **CA-06**
- **DoD:** `test_ca06_wordlist_a4_document` verde; impressão real conferida.
- **Status:** ✅ done

### BL-306 — `watch_only_<fp>.json` + QR da `zpub`
- **P0** · 1d · `export-engineer` · **CA-05**
- **DoD:** `test_ca05_watch_only_has_no_secrets` verde; importação no Sparrow.
- **Status:** ✅ done

### BL-307 — Teste anti-vazamento por varredura de artefatos
- **P0** · 0,5d · `qa-acceptance` · **CA-05**
- Gera todos os artefatos em `tmp_path` e procura palavras da seed / `xprv` / passphrase nos arquivos públicos.
- **Status:** ✅ done

### BL-308 — Aba de Auditoria / Recuperação Inversa na GUI
- **P1** · 0,5d · `ui-engineer` · **SPEC §4.4**
- **Status:** ✅ done

### BL-309 — Entropia híbrida na GUI (dados/moedas)
- **P2** · 0,5d · `ui-engineer`
- **Status:** ✅ done

---

## S4 — Auditoria, Empacotamento & Release (14/12 → 20/12)

### BL-401 — Auditoria estática completa (AUDIT §1)
- **P0** · 0,5d · `security-auditor`
- Imports de rede, `random`, `eval/exec`, `shell=True`; relatório em `docs/audit/S4-static.md`.
- **Status:** ✅ done

### BL-402 — Lock de dependências por hash
- **P0** · 0,5d · `release-engineer`
- `requirements.lock` com `--require-hashes` (`pillow==13.0.0`, `qrcode==8.2`, zero transitivas extras).
- **Status:** ✅ done

### BL-403 — AppImage
- **P0** · 1,5d · `release-engineer`
- `packaging/appimage/{AppRun,bip84-vault.desktop,build_appimage.sh}` + ícone; SHA-256 publicado.
- **Status:** ✅ done

### BL-404 — Manifesto Flatpak sem `--share=network`
- **P2** · 1d · `release-engineer`
- **Status:** ✅ done

### BL-405 — Auditoria cruzada com o oráculo (AUDIT §2)
- **P0** · 0,5d · `security-auditor` + `qa-acceptance`
- **Status:** ✅ done

### BL-406 — Simulação de recuperação + importação Watch-Only no Sparrow (AUDIT §4–5)
- **P0** · 0,5d · `qa-acceptance` (humano executa)
- **Status:** ✅ done

### BL-407 — Documentação final, CHANGELOG e tag `v0.1.0`
- **P0** · 0,5d · `release-engineer`
- **Status:** ✅ done

### BL-408 — Publicação no remoto (GitHub) + FUNDING real
- **P1** · 0,5d · `release-engineer`
- Publicado em `git@github.com:brunocorisco86/cold-bip84-generator.git` (`main` + tag `v0.1.0`).
- **Status:** ✅ done

### BL-409 — Spike Rust (`egui` + `bip39` + `zeroize`)
- **P2 / stretch** · 1d · `crypto-engineer`
- Protótipo de derivação CA-01 em Rust + nota comparativa (ADR-0003).
- **Status:** ☐ todo

---

## Sprint 5 — Entropia Híbrida Expandida (Planejamento / Ideação)

### BL-501 — Pop-up / Seção dedicada de Coleta de Entropia Multimodal
- **P1** · 2d · `crypto-engineer` + `ui-engineer`
- **Ideação:** Substituir ou complementar o campo simples de texto por um modal/seção dedicada de entropia mista que combina fontes locais e perguntas pessoais memoráveis via `SHA-256` antes do XOR/mistura com `secrets.token_bytes()` (CSPRNG continua obrigatório e dominante):
  - **Sinais locais do host/momento:** `MAC-Address` (interface selecionada), `SSID conectado` (via `nmcli`/estado capturado antes do Air-Gap) e `TempoAtual` (timestamp de alta resolução + nanossegundos).
  - **Entradas humanas personalizadas:** Animal de estimação (tipo de animal), País, Estilo de música, Estilo de pintura.
  - **Random Select:** Botão para sortear/combinar sugestões ou sal adicional via CSPRNG (`secrets.choice`), com preview do hash SHA-256 resultante antes de gerar a seed.
- **Status:** ✅ done

### BL-502 — Sanitização de sinais pessoais e testes anti-viés (CA-01)
- **P1** · 1d · `crypto-engineer` + `qa-acceptance`
- Garantir que `extra_entropy` nunca reduza a entropia do CSPRNG (sempre `CSPRNG XOR SHA256(CSPRNG || extra_entropy)`) e que inputs pessoais sejam limpos da memória após a geração.
- **Status:** ✅ done

---

## Sprint 6 — Melhoria de UX/UI & Remodelação Visual

### BL-601 — Extração de prints atuais e especificação JSON de layout
- **P1** · 1d · `ui-engineer`
- **Ideação:** Capturar screenshots de todas as abas/estados da interface atual (Online, Air-Gap, Carteira Gerada, Modal de Sanidade, Recuperação/Auditoria) e extrair um mapa estruturado em JSON descrevendo hierarquia de zonas, espaçamentos, tipografia, paleta, fluxos de clique e pontos de fricção.
- **Status:** ✅ done

### BL-602 — Remodelação completa da interface (Ergonomia & Hierarquia Visual)
- **P1** · 3d · `ui-engineer`
- Usar o JSON extraído em `BL-601` como baseline para redesenhar o layout com foco em leitura rápida da `zpub`/endereços/QR Code, cards responsivos, indicadores visuais de progresso (1→2→3→4) e refinamento do tema Dark Mode.
- **Status:** ✅ done

---

## Sprint 7 — Publicação no Flathub

### BL-701 — Metadados AppStream, screenshots e validação `flatpak-builder-lint`
- **P1** · 1d · `release-engineer`
- Criar `org.zerotrustblock.Bip84Vault.metainfo.xml`, incluir screenshots oficiais e validar com `org.flatpak.Builder` / `appstreamcli validate` mantendo zero permissões de rede (`--share=network` ausente).
- **Status:** ☐ todo

### BL-702 — Submissão e Pull Request no repositório `flathub/flathub`
- **P1** · 1d · `release-engineer`
- Preparar `flathub.json`, testar build reprodutível offline com fontes/wheels vendoreadas por SHA-256 e abrir PR oficial no Flathub após `v0.2.0`.
- **Status:** ☐ todo

---

## Sprint 8 — Auditoria Matemática & Gráfico Radar (`v0.3.0`)

### BL-801 — Motor de métricas de Entropia & BIP39 (`wallet_metrics.py`: $M_1$–$M_3$)
- **P1** · 1d · `cryptologist` + `crypto-engineer`
- Implementar `M1` (Entropia de Colisão Rényi $H_2$ em nibbles + Monobit), `M2` (Runs NIST + Autocorrelação multilag) e `M3` (Dispersão circular de índices `0001–2048` calibrada por Dirichlet + anti-progressão aritmética) 100% em Python stdlib (`math`).
- **Status:** ✅ done

### BL-802 — Métricas de Curva Elíptica `secp256k1` ($M_4$–$M_6$: Bordas, NAF, KS)
- **P1** · 1d · `ecc-mathematician` + `crypto-engineer`
- Implementar `M4` (Margem algébrica de bordas degeneradas do escalar $k$ em RAM efêmera), `M5` (Densidade NAF & Hamming de $x(P_{\text{acct}})$ com platô $\pm 3\sigma$) e `M6` (Dispersão KS no grupo $E(\mathbb{F}_p)$ + `chain_code`).
- **Status:** ✅ done

### BL-803 — `mnemonic_to_entropy()` e integração segura em `crypto_engine.py`
- **P1** · 0,5d · `crypto-engineer` + `security-auditor`
- Adicionar `mnemonic_to_entropy(mnemonic)` validando checksum BIP39 e `derive_bip84_with_metrics(...)` garantindo zero exposição de $k$, $E$ ou contadores brutos em `WalletInfo`/`WalletMetrics`.
- **Status:** ✅ done

### BL-804 — Componente `RadarChartCanvas` (`tk.Canvas`) abaixo do QR da `zpub`
- **P1** · 1d · `ui-engineer`
- Criar `src/bip84_vault/ui_radar.py` com hexágono concêntrico Dark Mode e acoplar na coluna `qr_col` de `ui_main.py` abaixo do QR Code da `zpub`.
- **Status:** ✅ done

### BL-805 — Suíte de testes estatísticos, vetores extremos e anti-vazamento
- **P0** · 1d · `qa-acceptance`
- Criar `tests/test_wallet_metrics.py` cobrindo `abandon...about`, `0xAA*16`, sequências, bordas de `secp256k1`, 100 amostras CSPRNG e garantia de zero vazamento em `WalletMetrics`.
- **Status:** ✅ done

### BL-806 — Atualização de `UI_GUIDELINES.md`, `ROADMAP.md` e auditoria estática
- **P1** · 0,5d · `security-auditor`
- Documentar a nova coluna/radar em `UI_GUIDELINES.md`, atualizar `ROADMAP.md` e validar `ruff` + AST de segurança.
- **Status:** ✅ done

### BL-807 — Banner de Nota/Alerta de Saúde + Recomendações e Tabela Mnemônica em Markdown
- **P1** · 0,5d · `ui-engineer`
- Exibir nota de saúde (`0–100`), banner de alerta de alto contraste (verde/âmbar/vermelho, com `showwarning` em `< 70`) + recomendações por eixo, e formatar `_render_seed_table()` como tabela Markdown GFM.
- **Status:** ✅ done

---

## Sprint 9 — Relatório ELI5 de Entropia, 100 Endereços & Progress Bar

### BL-901 — Avaliação de métricas nos 100 primeiros endereços (`AddressScoreSummary`)
- **P1** · 0,5d · `crypto-engineer` + `ecc-mathematician`
- Ampliar `derive_bip84_with_metrics` para avaliar os 100 primeiros endereços (`m/84'/0'/0'/0/0..99`) com resumo estatístico (média, mín, máx, % saudável) e scores individuais dos 10 primeiros endereços públicos.
- **Status:** ✅ done

### BL-902 — Relatório HTML ELI5 (`entropy_report_<fp>.html`) e inclusão no pacote
- **P1** · 1d · `export-engineer` + `ui-engineer`
- Criar `export_entropy_report()` explicando em linguagem ELI5 a geração das chaves, cada uma das 6 métricas, a nota da carteira e o score dos endereços; incluir em `export_cold_bundle()` e adicionar botão na Zona 4.
- **Status:** ✅ done

### BL-903 — Progress bar assíncrona na Recuperação Inversa e testes anti-vazamento
- **P1** · 0,5d · `ui-engineer` + `qa-acceptance`
- Migrar `_on_recover_audit` para `_run_async` garantindo animação contínua da `Progressbar`, e cobrir `AddressScoreSummary` + `entropy_report_<fp>.html` em `tests/`.
- **Status:** ✅ done

---

## Sprint 10 — Chaves Públicas, Botões de Copiar & Pop-up ELI5

### BL-1001 — Chave pública comprimida (`Address.pubkey`) nos Artefatos e Relatório
- **P1** · 0,5d · `crypto-engineer` + `export-engineer`
- Adicionar `pubkey: str = ""` em `Address` (`crypto_engine.py`) e exibir a chave pública comprimida (`02/03...`) nos Artefatos da UI e na tabela de endereços de `entropy_report_<fp>.html`.
- **Status:** ✅ done

### BL-1002 — Notas das métricas nos Artefatos e botões de copiar texto
- **P1** · 0,5d · `ui-engineer`
- Exibir notas individuais (`M1`–`M6`) no texto de Artefatos e adicionar botões `📋 Copiar Texto` (Artefatos) e `📋 Copiar Tabela` (Tabela Mnemônica).
- **Status:** ✅ done

### BL-1003 — Apresentação e pop-up ELI5 abaixo do Gráfico Radar
- **P1** · 0,5d · `ui-engineer` + `qa-acceptance`
- Adicionar título sobre o gráfico radar e botão `❓ Explicar Métricas (ELI5)` abaixo dele abrindo modal Dark Mode com a explicação de cada métrica e scores atuais.
- **Status:** ✅ done

---

## Sprint 12 — Mapa Visual de Dispersão BIP39 ("Ligue os Pontos")

### BL-1201 — Gerador PNG do diagrama quadrado 64×32 e inclusão no pacote (`exporter.py`)
- **P1** · 0,5d · `export-engineer`
- Implementar `render_seed_constellation_png_bytes()` e `export_seed_constellation_png()` (`seed_constellation_<fp>.png`) com grade 64×32 = 2048, rabisco colorido (Início → Fim), legenda e aviso Cold; incluir em `export_cold_bundle()`.
- **Status:** ✅ done

### BL-1202 — Botão e pop-up com download PNG abaixo de Explicar Métricas (`ui_main.py`)
- **P1** · 0,5d · `ui-engineer` + `qa-acceptance`
- Adicionar botão `🗺 Mapa Dispersão BIP39` abaixo de `❓ Explicar Métricas (ELI5)`, abrindo modal Dark Mode com a imagem e botão `💾 Baixar PNG`.
- **Status:** ✅ done

---

## Sprint 11 — Entropia Multimodal Air-Gapped Instantânea & Presets

### BL-1101 — Telemetria local de hardware sem subprocessos (`network_guard.py`)
- **P1** · 0,5d · `airgap-engineer`
- Remover coleta de `ssid` via `nmcli` e ler diretamente `/sys` e `/proc` (`mac_address`, `firmware`, `processor`, `memory`, `cpu_temp`) em < 2 ms para abertura instantânea do modal.
- **Status:** ✅ done

### BL-1102 — 6 novas categorias temáticas, barra de Presets e layout 2 colunas (`ui_main.py`)
- **P1** · 1d · `ui-engineer` + `qa-acceptance`
- Expandir `MULTIMODAL_OPTIONS` com `biblia`, `lotr`, `materia`, `estacoes`, `cardeais` e `cores` (≥ 24 opções cada), adicionar barra de Presets e reorganizar o modal multimodal em 2 colunas.
- **Status:** ✅ done


---

## Sprint 13 — Nova Interface GTK4 + libadwaita (`v0.3.0`, pré-Flathub)

### BL-1301 — ADR-0003, Máquina de Estados Headless (`ui/state.py`) & Clipboard GDK4
- **P0** · 0,5d · `ui-engineer` + `airgap-engineer`
- Documentar [ADR-0003](docs/adr/0003-ui-framework-gtk4-libadwaita.md), extrair `VaultState` 100% testável sem servidor gráfico (`tests/test_ui_state.py`) e atualizar `memory_sanitizer.clear_clipboard()` para `Gdk.Clipboard` (Wayland/X11).
- **Status:** ✅ done

### BL-1302 — Janela Principal `Adw.ApplicationWindow`, 4 Zonas & Radar Cairo Vetorial
- **P0** · 1,5d · `ui-engineer`
- Implementar `style.css`, `_gtk.py`, `app.py`, `window.py`, `widgets/{airgap_banner,config_panel,results_panel,action_bar,radar_canvas}.py` e integrar `main.py` (com `--legacy-tk`).
- **Status:** ✅ done

### BL-1303 — Diálogos `Adw.Dialog` & Aba Recuperar/Auditar
- **P0** · 1d · `ui-engineer`
- Implementar modais `sanity.py`, `multimodal.py` (6 abas / 31 categorias / presets), `info_dialogs.py` (ELI5, Constelação BIP39, Doações) e `views/recovery_view.py`.
- **Status:** ✅ done

### BL-1304 — Empacotamento AppImage + Manifesto Flatpak `org.gnome.Platform` & Validação
- **P0** · 0,5d · `release-engineer`
- Atualizar `packaging/flatpak/org.zerotrustblock.Bip84Vault.yml` para `org.gnome.Platform//47` (zero `--share=network`), endurecer `packaging/appimage/AppRun` e gerar `dist/BIP84OfflineVault-x86_64.AppImage` para testes manuais antes do merge em `main` (`v0.3.0`).
- **Status:** ✅ done


---

## Sprint 14 — Configurações (⚙) & Internacionalização (`en`, `pt_BR`, `es`, `zh_CN`)

> **Idiomas alvo:** Inglês (`en`, padrão internacional), Português (`pt_BR`, nativo), Espanhol (`es`) e Chinês Simplificado (`zh_CN`).
> **Regra criptográfica inquebrável (CA-02):** A wordlist BIP39 (`0001–2048`) permanece **sempre em inglês** conforme padrão de interoperabilidade; a tradução cobre 100% da interface, diálogos, artefatos HTML, relatórios ELI5 e manuais.

### BL-1401 — Motor `i18n.py`, persistência de preferências e catálogos (`en`, `pt_BR`, `es`, `zh_CN`)
- **P1** · 1d · `ui-engineer`
- Criar `src/bip84_vault/i18n.py` (`t(key, **kwargs)`, `set_locale()`, `get_locale()`, detecção automática do `LANG` do sistema com fallback `en`), persistência local em `~/.config/bip84-vault/settings.json` (sem rede) e catálogos JSON/dict para `en`, `pt_BR`, `es` e `zh_CN`.
- **Status:** ✅ done

### BL-1402 — Botão ⚙ Configurações (`Adw.PreferencesDialog`) no HeaderBar
- **P1** · 0,5d · `ui-engineer`
- Substituir a entrada escondida no menu por um botão dedicado com ícone de engrenagem (`emblem-system-symbolic`) no `HeaderBar`, abrindo `Adw.PreferencesDialog` com **Idioma (EN / PT-BR / ES / 中文)** e **Pasta Padrão de Exportação**.
- **Status:** ✅ done

### BL-1403 — Tradução completa da Interface GTK4 & Diálogos
- **P1** · 1,5d · `ui-engineer`
- Internacionalizar todas as strings de `window.py`, `widgets/` (Zonas 1–4 + Stepper), `dialogs/` (Sanidade, Multimodal, ELI5, Constelação, Doações), `views/recovery_view.py` e `state.py`, com aplicação imediata ou aviso claro ao trocar idioma.
- **Status:** ✅ done

### BL-1404 — Tradução de Artefatos HTML, Relatório ELI5 e Métricas
- **P1** · 1,5d · `export-engineer` + `crypto-engineer`
- Internacionalizar `cold_backup_<fp>.html`, `entropy_report_<fp>.html`, `metal_punch_guide_<fp>.html`, `recovery_playbook_<fp>.html`, `bip84_spec_summary.txt` e os textos descritivos/ELI5/recomendações de `wallet_metrics.py` nos 4 idiomas (`en`, `pt_BR`, `es`, `zh_CN`), preservando compatibilidade CJK em fontes/CSS de impressão.
- **Status:** ✅ done

### BL-1405 — Testes de integridade de locales (`tests/test_i18n.py`) e auditoria anti-vazamento
- **P0** · 0,5d · `qa-acceptance`
- Garantir paridade 100% de chaves entre `en`, `pt_BR`, `es` e `zh_CN` (zero chaves órfãs ou placeholders quebrados) e validar geração de artefatos nos 4 idiomas sem regressão nos CAs.
- **Status:** ✅ done

### BL-1406 — Internacionalização do diálogo de Entropia Multimodal & Catálogo de Temas
- **P1** · 1d · `ui-engineer`
- Traduzir botões, cabeçalhos, labels, presets e categorias/temas (`multimodal_catalog.py` + `dialogs/multimodal.py`) nos 5 idiomas (`en`, `pt_BR`, `es`, `zh_CN`, `ru`).
- **Status:** ✅ done

### BL-1407 — Internacionalização de cabeçalhos da Tabela Mnemônica, Artefatos Watch-Only & Revisão de nomes de arquivos
- **P1** · 0,5d · `ui-engineer` + `export-engineer`
- Traduzir cabeçalhos da tabela Markdown (`Pos | Palavra | Cód. | Binário`), texto de artefatos Watch-Only (`state.py`), banner de saúde/recomendações (`wallet_metrics.py`) e revisar padronização dos nomes de arquivos exportados.
- **Status:** ✅ done

### BL-1408 — Síntese de labels em Cirílico (`ru.json`) & Remoção de redundância de menus no HeaderBar
- **P1** · 0,5d · `ui-engineer`
- Encurtar textos de botões em `ru.json` que ficaram cortados na largura padrão e consolidar o menu do `HeaderBar` removendo a redundância entre o botão de engrenagem (`⚙`) e o menu de 3 pontos (`open-menu-symbolic`).
- **Status:** ✅ done

### BL-1409 — Internacionalização do Modal Doar, Tooltips ELI5, Inspetor 256-bit & Telemetria/Categorias Novas
- **P1** · 0,5d · `ui-engineer`
- Traduzir nos 5 idiomas (`en`, `pt_BR`, `es`, `zh_CN`, `ru`, via skill `i18n-locales`): novo modal **💛 Doar** (propósito, apelo, bloco *Don't trust, verify*), todas as dicas **ELI5 em hover** das 4 zonas, máxima Bitcoin no Stepper, pop-up **🔍 Inspecionar Composição (256 bits)**, ajuda `❓` multimodal, novos campos de hardware (`UEFI / Certificados`, `Armazenamento / FW`, `Hardware PCI IDs`) e as 10 novas categorias (`corao`, `tribos_povos`, `fast_food`, `relogios`, `grifes`, `avioes`, `companhias_aereas`, `bancos`, `seguradoras`, `acoes_mercado`).
- **Status:** ✅ done

---

## Sprint 15 — Nova Aba: Gravar em USB / Disco Removível

> Nova aba no `Adw.ViewStack` posicionada logo após **Recuperar & Auditar**, dedicada à gravação segura, verificada e redundante dos backups em pendrives ou discos removíveis offline.

### BL-1501 — Detecção de discos/USB removíveis e verificação de volume vazio
- **P0** · 1d · `airgap-engineer`
- Listar exclusivamente dispositivos removíveis via `/sys/block` e `lsblk`/`findmnt` (`shell=False`, nunca expor disco raiz/sistema), exibindo capacidade, sistema de arquivos, ponto de montagem e indicando claramente se o volume está **vazio** ou já contém arquivos.
- **Status:** ✅ done

### BL-1502 — Gravação não-destrutiva em subpasta discreta (formatação adiada)
- **P0** · 1d · `airgap-engineer`
- Gravação estritamente não-destrutiva em subpasta com timestamp discreto (`backup_YYYYMMDD_HHMMSS`) preservando dados existentes no volume (formatação `pkexec mkfs.*` adiada por segurança).
- **Status:** ✅ done

### BL-1503 — Gravação redundante (1 a 10 cópias) com ou sem senha AES-256 e verificação pós-sync
- **P0** · 1d · `export-engineer` + `airgap-engineer`
- Permitir gravar de **1 até 10 cópias independentes** (`copy_01_<pacote>`…`copy_10_<pacote>`) para fallback contra corrupção de arquivos/bit-rot em mídia flash, com escolha entre pacote **criptografado AES-256 (`.tar.gz.gpg`)** ou **sem senha (`.zip`)**, seguida de `os.fsync()` + conferência SHA-256 de cada cópia gravada.
- **Status:** ✅ done

### BL-1504 — Aba `Gravar em USB/Disco` no `Adw.ViewStack` (GTK4) e testes com mocks
- **P1** · 1d · `ui-engineer` + `qa-acceptance`
- Criar `src/bip84_vault/ui/views/usb_writer_view.py` integrada após `Recuperar & Auditar` (internacionalizada nos 5 idiomas via `i18n-locales`) e suíte `tests/test_usb_writer.py` com mocks de `/sys/block`, verificação de disco vazio, múltiplas cópias e proteção contra gravação em disco de sistema.
- **Status:** ✅ done

---

## Sprint 16 — Branding (`seedaegis`), Landing Page (`brunoconter.tech/SeedAegis`), Release `v0.3.0` & Flathub

> Preparação completa de branding, documentação em inglês, landing page estática ultraleve na VPS Hostinger e empacotamento AppStream/Flatpak para publicação oficial no Flathub (`tech.brunoconter.SeedAegis`).

### BL-1601 — Landing page estática (`site/`) e deploy Caddy em `brunoconter.tech/SeedAegis`
- **P0** · 1d · `ui-engineer` + `release-engineer`
- Página estática HTML5/CSS3 (< 100 KB, zero JS externo) com downloads apontando para GitHub Releases e Flathub CDN, servida por Caddy com `encode zstd gzip`, `Cache-Control` e endpoint `/.well-known/org.flathub.VerifiedApps.txt`.
- **Status:** ✅ done

### BL-1602 — Branding (`seedaegis`), `README.md` (EN) + `README.pt-BR.md` e bump `v0.3.0`
- **P0** · 0.5d · `release-engineer`
- Atualizar `README.md` para inglês como idioma principal com link para `README.pt-BR.md`, atualizar metadados em `pyproject.toml`, `__init__.py` e `CHANGELOG.md` para `0.3.0`.
- **Status:** ✅ done

### BL-1603 — AppStream MetaInfo (`tech.brunoconter.SeedAegis.metainfo.xml`)
- **P0** · 0.5d · `release-engineer`
- Criar MetaInfo compatível com `appstreamcli validate` / Flathub (`CC0-1.0`, `MIT`, `oars-1.1`, `releases`, `screenshots`).
- **Status:** ✅ done

### BL-1604 — Manifesto Flatpak Flathub (`tech.brunoconter.SeedAegis.yml`) e alinhamento de App-ID
- **P0** · 1d · `release-engineer` + `security-auditor`
- Migrar `APP_ID` para `tech.brunoconter.SeedAegis` (`app.py`, `window.py`, `info_dialogs.py`, `.desktop`, ícones hicolor, `build_appimage.sh`) e preparar manifesto Flatpak sem `--share=network`.
- **Status:** ✅ done

### BL-1605 — Release `v0.3.0` e submissão no Flathub (`new-pr`)
- **P0** · 0.5d · `release-engineer`
- Reconstruir AppImage, validar suíte completa e orientar/preparar tag `v0.3.0` + PR em `flathub/flathub`.
- **Status:** 🔄 in_progress

---

## Sprint 17 — Implantação no Fedora COPR (`brunocorisco86/seedaegis`)

> Distribuição nativa em `.rpm` para Fedora Linux (41, 42 e Rawhide) via Fedora COPR, construída offline a partir do repositório GitHub com `.copr/Makefile` e `packaging/rpm/seedaegis.spec` enquanto o prazo de histórico do Flathub (`too new`, 1–2 meses) é cumprido.

### BL-1701 — Manifesto RPM (`packaging/rpm/seedaegis.spec`)
- **P0** · 0,5d · `release-engineer`
- Criar `packaging/rpm/seedaegis.spec` (`noarch`) usando `%pyproject_wheel` / `%pyproject_install`, instalando `bip84-vault`, `io.github.brunocorisco86.seedaegis.desktop`, `io.github.brunocorisco86.seedaegis.metainfo.xml` e ícones `hicolor/` (`256x256`, `512x512`, `scalable`).
- Declarar dependências nativas do Fedora: `python3-gobject`, `gtk4`, `libadwaita`, `python3-qrcode`, `NetworkManager` (`nmcli`) e `util-linux` (`rfkill`).
- **DoD:** `.spec` sintaticamente válido com `%files` completos e licença `MIT`.
- **Status:** ✅ done

### BL-1702 — Integração automática GitHub → COPR (`.copr/Makefile`)
- **P0** · 0,5d · `release-engineer`
- Criar `.copr/Makefile` no padrão oficial do COPR (target `srpm` recebendo `outdir`), empacotando o tarball fonte e executando `rpmbuild -bs` sem acesso à rede na etapa de build.
- **DoD:** `.copr/Makefile` testável localmente e pronto para webhook/SCM do COPR.
- **Status:** ✅ done

### BL-1703 — Validação de build SRPM/RPM em ambiente Fedora (`mock` / container)
- **P1** · 0,5d · `release-engineer` + `qa-acceptance`
- Validar geração do `.src.rpm`, rodar `rpmlint` e testar instalação limpa em Fedora 41/42 confirmando abertura da UI GTK4, QR Code da `zpub` e ícones.
- **DoD:** `rpmlint` sem erros críticos e `bip84-vault` executando no Fedora.
- **Status:** ☐ todo

### BL-1704 — Criação e publicação no Fedora COPR (`brunocorisco86/seedaegis`)
- **P0** · 0,5d · `release-engineer`
- Criar o repositório `brunocorisco86/seedaegis` em `copr.fedorainfracloud.org` (chroots `fedora-41-x86_64`, `fedora-42-x86_64`, `fedora-rawhide-x86_64`), configurar build via GitHub + `.copr/Makefile` e disparar o primeiro build.
- **DoD:** Pacote `seedaegis` disponível via `dnf copr enable brunocorisco86/seedaegis && dnf install seedaegis`.
- **Status:** ✅ done

### BL-1705 — Documentação COPR no `README.md` e Landing Page
- **P1** · 0,5d · `release-engineer` + `ui-engineer`
- Adicionar instruções de instalação via `dnf copr` no `README.md`, `README.pt-BR.md` e botão/comando na landing page `site/index.html` (`brunoconter.tech/SeedAegis/`).
- **DoD:** Documentação e landing page atualizadas com o canal Fedora COPR.
- **Status:** ✅ done

---

## Sprint 18 — Empacotamento e Publicação no AUR (`seedaegis` `v0.3.1`)

> Distribuição nativa para Arch Linux e derivados (CachyOS, EndeavourOS, Manjaro, Garuda) via **AUR** (`yay -S seedaegis` / `paru -S seedaegis`), construída 100% offline a partir do código-fonte (pacote estável `seedaegis`, `arch=('any')`, `sha256sums` fixo — sem `-git` para preservar auditabilidade *"Don't trust, verify"*), com regra Polkit opt-in e orientações refinadas quando o Air-Gap automático não puder desativar a rede.

### BL-1801 — Manifesto AUR (`packaging/aur/PKGBUILD`, `seedaegis.install` e `.SRCINFO`)
- **P0** · 0,5d · `release-engineer`
- Criar `packaging/aur/PKGBUILD` (PEP 517 `python -m build --wheel --no-isolation`, `python -m installer`, `check()` rodando `PYTHONPATH=src pytest -q`, instalação de `.desktop`, `metainfo.xml`, ícones `hicolor/`, licença `MIT` e regra Polkit opt-in em `/usr/share/doc/seedaegis/90-bip84-vault-network.rules`).
- Criar `packaging/aur/seedaegis.install` (`post_install()`) exibindo o comando de opt-in Polkit e orientação para usuários de `iwd`/`systemd-networkd`.
- **DoD:** `PKGBUILD` + `seedaegis.install` + `.SRCINFO` gerados conforme *Arch Python Package Guidelines*.
- **Status:** ✅ done

### BL-1802 — Refinamento das orientações quando o Air-Gap automático falhar (5 idiomas)
- **P0** · 0,5d · `ui-engineer` + `airgap-engineer`
- Refinar `airgap.still_online_body` nos 5 locales (`en`, `pt_BR`, `es`, `ru`, `zh_CN`) com passo a passo claro quando `go_offline()` não conseguir desativar a rede: desligamento manual (cabo/Wi-Fi/`sudo rfkill block all`), comando pronto de opt-in da regra Polkit (`/usr/share/doc/seedaegis/90-bip84-vault-network.rules`) para NetworkManager, e aviso para ambientes `iwd`/`systemd-networkd` ou Flatpak sandbox.
- **DoD:** Paridade 100% em `tests/test_i18n.py` e textos claros nos 5 idiomas.
- **Status:** ✅ done

### BL-1803 — Script de validação automatizada em Arch Linux limpo (`scripts/test_aur_docker.sh`)
- **P0** · 0,5d · `release-engineer` + `qa-acceptance`
- Criar `scripts/test_aur_docker.sh` usando container efêmero `archlinux:latest` (usuário não-root `builder`) para rodar `makepkg` (incluindo `check()` com `pytest`), `namcap PKGBUILD *.pkg.tar.zst`, `makepkg --printsrcinfo` e smoke test após `pacman -U` (`bip84-vault --help`).
- **DoD:** Build verde, `namcap` sem erros (`E:`) e smoke test passando no container Arch.
- **Status:** ✅ done

### BL-1804 — Release patch `v0.3.1` & `sha256sums` real no `PKGBUILD`
- **P0** · 0,5d · `release-engineer`
- Bump consistente para `0.3.1` (`pyproject.toml`, `src/bip84_vault/__init__.py`, `packaging/rpm/seedaegis.spec`, `packaging/flatpak/io.github.brunocorisco86.seedaegis.metainfo.xml`, `CHANGELOG.md`) garantindo que o tarball oficial da tag `v0.3.1` no GitHub já contenha o `pyproject.toml` PEP 621 corrigido; atualizar `pkgver=0.3.1` e `sha256sums` real no `PKGBUILD` e `.SRCINFO`.
- **DoD:** Tag `v0.3.1` publicada no GitHub e `sha256sums` validado contra `v0.3.1.tar.gz`.
- **Status:** ✅ done (consolidado em `v0.4.0`)

### BL-1805 — Publicação no AUR (`ssh://aur@aur.archlinux.org/seedaegis.git`) e guia de manutenção
- **P0** · 0,5d · `release-engineer`
- Registrar conta/chave SSH Ed25519 no `aur.archlinux.org`, publicar `PKGBUILD`, `.SRCINFO` e `seedaegis.install` no repositório `seedaegis.git` do AUR e documentar o checklist de atualização em `packaging/aur/README.md`.
- **DoD:** Pacote `seedaegis` disponível em `https://aur.archlinux.org/packages/seedaegis` via `yay -S seedaegis` / `paru -S seedaegis`.
- **Status:** 🔄 doing (guia em `packaging/aur/README.md`; aguardando push no AUR após `git push origin main v0.4.0`)

### BL-1806 — Documentação Arch Linux / AUR no `README.md`, `README.pt-BR.md` e Landing Page
- **P1** · 0,5d · `release-engineer` + `ui-engineer`
- Adicionar seção Arch Linux / AUR (`yay -S seedaegis` / `paru -S seedaegis`) em `README.md`, `README.pt-BR.md` (corrigindo numeração duplicada) e botão/comando na landing page `site/index.html`.
- **DoD:** Documentação e landing page atualizadas com o canal AUR.
- **Status:** ✅ done

---

## Sprint 19 — Auditoria de Exposição Quântica & Reuso de Endereços (`zpub`)

> **Storytelling:** O maior risco prático de computadores quânticos (Algoritmo de Shor) em carteiras Bitcoin BIP84 (`bc1q...` / P2WPKH) está em **endereços reutilizados** — uma vez que o primeiro gasto expõe a chave pública `secp256k1` no `scriptWitness`, enquanto endereços que nunca gastaram mantêm proteção por `HASH160`.
> **Arquitetura (Opção A + B):** Nova **4ª aba** no `Adw.ViewStack` (**`🛡️ Auditoria Quântica`**) mantendo o app desktop **100% offline / Zero Rede** (`src/bip84_vault/` e Flatpak sem `--share=network`), integrada a um **CLI companion separado** (`tools/seedaegis-watch-fetch.py`, suporte a nó próprio/Tor/Esplora) e a uma **página web estática client-side** (`site/quantum/index.html`), com exportação/importação **com ou sem criptografia GPG (AES-256)**, **interlock obrigatório de RAM** ao entrar na aba e **alerta explícito de ambiente quente (conectado)**.

### BL-1901 — Derivação pública BIP32/BIP84 a partir de `zpub` (stdlib pura)
- **P0** · 1d · `crypto-engineer`
- Implementar `derive_addresses_from_zpub(zpub, branch=0|1, count=20)` em Python stdlib puro (sem chave privada), validando checksum Base58Check e versão SLIP-132 (`0x04b24746`) para derivar endereços de recebimento (`0/*`) e troco (`1/*`) + testes cruzados contra o oráculo Ian Coleman.
- **DoD:** Derivação 100% compatível com o oráculo para recebimento e troco; rejeita `xprv`/`zprv` com erro explícito.
- **Status:** ✅ done

### BL-1902 — Motor `quantum_audit.py` (Classificação de Risco Quântico & Plano de Migração)
- **P0** · 1d · `crypto-engineer` + `security-auditor`
- Criar `src/bip84_vault/quantum_audit.py` (100% offline) lendo snapshots JSON (Esplora/Mempool.space, Sparrow/Electrum ou `seedaegis-watch-fetch`, com suporte a arquivos plain ou criptografados `.gpg` AES-256), classificando os 4 estados:
  - 🔴 **CRÍTICO (Mover Fundos):** `balance_sats > 0` e `spent_txo_count > 0` (pubkey exposta);
  - 🟡 **EXPOSTO (Vazio — Não Reusar):** `balance_sats == 0` e `spent_txo_count > 0`;
  - 🟢 **PROTEGIDO (`HASH160`):** `balance_sats > 0` e `spent_txo_count == 0`;
  - ⚪ **VIRGEM:** nunca utilizado (sugerido como destino seguro de migração).
- Calcular % do saldo em risco quântico, nota de higiene quântica (`0–100`) e plano de migração Watch-Only.
- **DoD:** Motor testado offline sem nenhum import de rede.
- **Status:** ✅ done

### BL-1903 — Utilitário CLI companion separado (`tools/seedaegis-watch-fetch.py`)
- **P1** · 1d · `release-engineer` + `airgap-engineer`
- Criar script standalone fora de `src/bip84_vault/` (preservando o invariante Zero Rede do pacote principal) que lê uma `zpub` ou lista watch-only (plain ou `.gpg`), consulta API Esplora (`mempool.space` ou nó próprio `http://127.0.0.1:3002`), suporta Tor (`--tor` / SOCKS5), respeita gap limit automático e grava `blockchain_snapshot_<fp>.json` com opção `--encrypt-gpg` (AES-256).
- **DoD:** Script CLI funcional em máquina online com opção GPG e documentação de privacidade.
- **Status:** ✅ done

### BL-1904 — Página estática client-side (`site/quantum/index.html`)
- **P1** · 1d · `ui-engineer` + `release-engineer`
- Criar página estática client-side em `site/quantum/index.html` (`brunoconter.tech/SeedAegis/quantum`, zero backend) com alerta de ambiente quente/privacidade, suporte a endpoint Esplora customizado (ex.: instância própria do usuário) e download de `blockchain_snapshot.json` para importação no SeedAegis offline.
- **DoD:** Página leve, responsiva, zero armazenamento em servidor e compatível com o schema de `quantum_audit.py`.
- **Status:** ✅ done

### BL-1905 — 4ª Aba GTK4 (`quantum_audit_view.py`), Interlock de RAM, Alerta de Ambiente Quente & GPG Opcional
- **P0** · 1,5d · `ui-engineer` + `airgap-engineer`
- Adicionar a 4ª aba no `Adw.ViewStack` (`src/bip84_vault/ui/views/quantum_audit_view.py`) com:
  - **Interlock obrigatório de RAM:** ao entrar/ativar a aba com segredos em RAM (`state.session.has_secrets`), exibir alerta bloqueante exigindo salvar/fechar ou limpar RAM + clipboard (`wipe()`) antes de prosseguir, evitando perda de dados da carteira gerada;
  - **Alerta explícito de Ambiente Quente (Conectado):** banner persistente + confirmação inicial informando que o fluxo envolve ambiente conectado e que **apenas `zpub`/endereços públicos** devem sair (nunca seed, passphrase ou chaves privadas);
  - Campo `zpub` / importar `watch_only.json`, exportação/importação **com ou sem criptografia GPG (AES-256)**, cards de resumo (% exposto vs protegido), tabela filtrável (🔴/🟡/🟢/⚪) e painel de plano de migração.
- **DoD:** Interlock de RAM e alertas validados; UI internacionalizada nos 5 idiomas (`i18n-locales`).
- **Status:** ✅ done

### BL-1906 — Relatório HTML ELI5 (`quantum_audit_<fp>.html`) com opção GPG (5 idiomas)
- **P1** · 0,5d · `export-engineer`
- Exportar relatório Watch-Only `quantum_audit_<fp>.html` (com opção com ou sem criptografia GPG AES-256, nos 5 idiomas: `en`, `pt_BR`, `es`, `ru`, `zh_CN`) explicando em linguagem acessível P2WPKH × Computação Quântica, lista de endereços 🔴 a migrar e checklist seguro de consolidação.
- **DoD:** Relatório HTML validado nos 5 idiomas e 100% livre de segredos (CA-05).
- **Status:** ✅ done

### BL-1907 — Suíte de testes `tests/test_quantum_audit.py` e guarda Zero Rede
- **P0** · 0,5d · `qa-acceptance`
- Cobrir derivação `zpub` contra oráculo, os 4 estados de risco quântico, cálculo de saldo exposto, interlock de RAM na entrada da aba, exportação/importação plain vs GPG (mockado), anti-vazamento e garantir que `test_policy_no_network_or_weak_rng_imports` permaneça 100% verde.
- **DoD:** Todos os testes verdes e zero regressão nos invariantes de segurança.
- **Status:** ✅ done
