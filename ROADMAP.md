# 🗺️ ROADMAP — SeedAegis (`bip84-offline-vault`)

> **Janela:** 23/11/2026 → 20/12/2026 · **4 sprints semanais** · Stack: Python 3.10+ / Tkinter / embit ([ADR-0001](docs/adr/0001-stack-python-and-oracle.md))
> Backlog detalhado: [BACKLOG.md](BACKLOG.md) · Critérios: [ACCEPTANCE_CRITERIA](docs/ACCEPTANCE_CRITERIA.md)

```mermaid
flowchart LR
  S0["S0 Bootstrap<br/>22/11 ✅"] --> S1["S1 Motor Cripto<br/>23–29/11 ✅"]
  S1 --> S2["S2 Air-Gap + Sanitização<br/>30/11–06/12"]
  S2 --> S3["S3 UI + Validação + Export<br/>07–13/12"]
  S3 --> S4["S4 Auditoria + Empacotamento<br/>14–20/12"]
  S4 --> R["🚀 v0.1.0 + remoto GitHub"]
```

---

## 🎯 Visão do mês

Ao final de 20/12/2026, uma aplicação desktop Linux que:
1. Gera seeds BIP39 12/24 palavras **offline**, deriva **BIP84** idêntico ao Ian Coleman (CA-01).
2. Exibe a seed em **palavra + `0001–2048` + binário** e imprime a wordlist A4 (CA-02, CA-06).
3. **Corta a rede** e impede religar sem sanitizar a memória (CA-03).
4. Obriga o **teste de sanidade** antes de exportar (CA-04).
5. Separa **Cold** (HTML) de **Watch-Only** (JSON/QR) sem vazamentos (CA-05).
6. É distribuída como **AppImage** auditável e passa no [AUDIT_CHECKLIST](docs/AUDIT_CHECKLIST.md).

---

## 📅 Sprints

### S0 — Bootstrap (22/11) ✅
Repositório local, docs organizadas, oráculo `iancoleman/bip39` como submódulo, esqueleto do pacote, testes de aceitação `xfail`, agentes e regras.

### S1 — Motor Criptográfico (23/11 → 29/11) ✅
| Meta | Agente líder | Revisão |
|---|---|---|
| **CA-01 e CA-02 verdes**, recuperação por índices | `crypto-engineer` | `security-auditor`, `qa-acceptance` |

Itens: BL-101 … BL-109 (100% concluídos). **Demo:** CLI de depuração (`python -m bip84_vault.crypto_engine --demo`) imprimindo fingerprint/zpub/endereços do vetor `abandon…about` lado a lado com o `bip39-standalone.html` e simulação CSPRNG com 12 palavras únicas.

### S2 — Air-Gap Guard & Sanitização (30/11 → 06/12)
| Meta | Agente líder | Revisão |
|---|---|---|
| **CA-03 verde** (com mocks) + teste manual em hardware | `airgap-engineer` | `security-auditor` |

Itens: BL-201 … BL-207. **Demo:** script de terminal que derruba/religa a rede no notebook ASUS X415 respeitando o interlock.

### S3 — Interface, Validação & Exportação (07/12 → 13/12)
| Meta | Agente líder | Revisão |
|---|---|---|
| **CA-04, CA-05, CA-06 verdes**, fluxo *poka-yoke* completo na GUI | `ui-engineer` + `export-engineer` | `qa-acceptance`, `security-auditor` |

Itens: BL-301 … BL-309. **Demo:** fluxo ponta a ponta Rede Off → Gerar → Validar → Exportar → Limpar & Religar.

### S4 — Auditoria, Empacotamento & Release (14/12 → 20/12)
| Meta | Agente líder | Revisão |
|---|---|---|
| **AUDIT_CHECKLIST 100%**, AppImage, tag `v0.1.0`, remoto | `release-engineer` | `security-auditor` (gate final) |

Itens: BL-401 … BL-409 (BL-409 = spike Rust opcional).

---

## 🔁 Cadência (leve, 1 dev + agentes)

| Quando | Ritual | Saída |
|---|---|---|
| Segunda | Planejamento do sprint | Itens movidos para `🔄 doing` no BACKLOG |
| Diário | Ciclo item → teste → commit | Commits Conventional, teste verde |
| Sexta | Demo + revisão de segurança | Relatório do `security-auditor` |
| Domingo | Workflow [`sprint-review`](.agents/workflows/sprint-review.md) | CHANGELOG atualizado, retro curta, ajuste do próximo sprint |

**Definition of Done (global):** teste automatizado verde · CA correspondente sem `xfail` · `ruff` limpo · guardas de política verdes · cruzado com o oráculo (quando cripto) · item marcado `✅` no BACKLOG · entrada no CHANGELOG.

---

## ⚠️ Riscos & mitigação

| Risco | Impacto | Mitigação |
|---|---|---|
| Limpeza de memória em CPython é *best-effort* (`str` imutável) | Médio | Segredos em `bytearray`, documentar em ADR, Rust como spike (BL-409) |
| `nmcli`/`rfkill` exigem privilégio | Médio | Fallback `pkexec`, regra Polkit documentada, "Modo Simulação" |
| Fonte monoespaçada ausente no Tkinter de Live USBs | Baixo | Fallback ordenado `JetBrains Mono → DejaVu Sans Mono → TkFixedFont` |
| Supply chain (`embit`, `qrcode`, `Pillow`) | Alto | Lock por hash (BL-402), revisão de diff de dependências, mínimo de deps |
| Divergência com o oráculo em casos de borda (passphrase unicode NFKD) | Alto | Vetores extras com unicode no BL-107 |
| Escopo do mês (UI + empacotamento) | Médio | Flatpak e Rust são *stretch*; AppImage é o mínimo |

---

## 🚀 Critério para ir ao remoto (GitHub)

- [ ] CA-01 … CA-06 verdes, sem `xfail` remanescente
- [ ] AUDIT_CHECKLIST seções 1 e 2 concluídas e registradas
- [ ] `.github/FUNDING.yml` e README preenchidos com dados reais (Silent Payment / Lightning)
- [ ] Varredura de histórico sem segredos (`git log -p | grep -Ei "xprv|zprv|wif"` vazio)
- [ ] Tag `v0.1.0` assinada

## 🔭 Pós-MVP (backlog futuro)
- **Sprint 5 (✅):** Entropia Híbrida Expandida (`BL-501`, `BL-502`).
- **Sprint 6 (✅):** Melhoria de UX/UI & Remodelação Visual (`BL-601`, `BL-602`).
- **Sprint 7 (☐):** Publicação no Flathub (`BL-701`, `BL-702`).
- **Sprint 8–12 (✅):** Auditoria Matemática (6 Métricas & `secp256k1`), Gráfico Radar, Relatório ELI5, Entropia Multimodal Air-Gapped (31 categorias em 6 temas) e Mapa Visual de Dispersão BIP39 (`v0.2.0`).
- **Sprint 13 (✅):** Migração modular da UI para **GTK4 + libadwaita** ([ADR-0003](docs/adr/0003-ui-framework-gtk4-libadwaita.md)), Gráfico Radar Cairo vetorial, Stepper Poka-Yoke `1→4` e `org.gnome.Platform` (`BL-1301` … `BL-1304`) — base para `v0.3.0`.
- **Sprint 14 (✅):** Menu único (3 pontos) + Configurações (`Adw.PreferencesDialog`), Internacionalização completa (**EN / PT-BR / ES / ZH-CN / RU**) cobrindo UI, diálogos (Multimodal, Doar, Inspetor 256-bit, ELI5), tooltips, artefatos e skill `i18n-locales` (`BL-1401` … `BL-1409`).
- **Sprint 15 (✅):** Nova aba **Gravar em USB/Disco** após *Recuperar & Auditar* — detecção de disco removível/vazio, gravação não-destrutiva em subpasta discreta, 1–10 cópias redundantes com `os.fsync()` + verificação SHA-256 e opção com/sem senha AES-256 (`BL-1501` … `BL-1504`).
- **Sprint 16 (🔄 em finalização):** Branding (`seedaegis`), Landing Page estática (`brunoconter.tech/SeedAegis`), AppStream MetaInfo, Flatpak Flathub e release `v0.3.0` (`BL-1601` … `BL-1605`).
- **Sprint 17 (✅):** Implantação no **Fedora COPR** (`brunocorisco86/SeedAegis`) com `packaging/rpm/seedaegis.spec`, `.copr/Makefile` e documentação (`BL-1701` … `BL-1705`).
- **Sprint 18 (☐ planejado):** Empacotamento e publicação no **Arch User Repository (AUR)** (`seedaegis` estável `v0.3.1`, `PKGBUILD` PEP 517, validação em Docker `archlinux:latest` + `namcap`, Polkit opt-in com `seedaegis.install` e refinamento das orientações Air-Gap nos 5 idiomas — `BL-1801` … `BL-1806`).
- **Sprint 19 (☐ planejado):** **4ª Aba — Auditoria de Exposição Quântica & Reuso de Endereços (`zpub`)** preservando o app **100% offline / Zero Rede** via arquitetura **Opção A + B** (CLI companion `tools/seedaegis-watch-fetch.py` com suporte a nó próprio/Tor + página estática client-side `site/quantum/index.html`), exportação/importação com ou sem criptografia **GPG (AES-256)**, **interlock obrigatório de RAM** na entrada da aba, alerta explícito de ambiente quente (somente `zpub`/endereços públicos, nunca seed/chaves privadas) e relatório HTML ELI5 (`BL-1901` … `BL-1907`).
- **Horizonte futuro:** BIP86 Taproot (`bc1p`) · SeedQR/CompactSeedQR · Multisig (`wsh(sortedmulti)`) · Build reproduzível bit-a-bit.
