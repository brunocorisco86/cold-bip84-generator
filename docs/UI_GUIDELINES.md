# 🎨 Diretrizes de Interface Gráfica (UI/UX Guidelines) — SeedShield (`bip84-offline-vault`)

Este documento define a arquitetura visual, o fluxo de interação e os padrões ergonômicos da interface gráfica (GUI), implementada nativamente em **GTK4 (`4.14+`) + libadwaita (`1.5+`)** ([ADR-0003](adr/0003-ui-framework-gtk4-libadwaita.md)) com fallback `--legacy-tk` durante a transição.

---

## 1. Princípios de Design (Security-First UX)

1. **Zero Ambiguidade Visual:** O usuário deve saber em menos de **1 segundo** se a máquina está **ONLINE (Perigo)** ou **OFFLINE (Seguro)** através de contraste cromático de tela inteira no topo.
2. **Prevenção de Erros Irreversíveis (*Poka-Yoke*):** O fluxo obriga a passagem por etapas sequenciais (Rede Off $\rightarrow$ Configuração $\rightarrow$ Geração $\rightarrow$ Teste de Sanidade $\rightarrow$ Exportação). Botões fora de contexto permanecem desabilitados.
3. **Tipografia Monoespaçada Obrigatória:** Todas as palavras, índices numéricos (`0001–2048`), binários, *fingerprints*, `zpub` e endereços `bc1q...` devem usar fontes monoespaçadas (`JetBrains Mono`, `Fira Code`, `Liberation Mono` ou `DejaVu Sans Mono`) para evitar confusão entre caracteres semelhantes (`0` vs `O`, `1` vs `l` vs `I`).
4. **Tema Escuro de Alto Contraste (Dark Mode Nativo):** Reduz reflexos em ambientes fechados e facilita a leitura prolongada durante transcrições manuais ou gravação em metal.

---

## 2. Layout Estrutural (Wireframe Lógico)

A janela principal deve ter tamanho mínimo de **`1024x720`** (responsiva) dividida em **4 zonas verticais fixas**:

```text
+-----------------------------------------------------------------------------------+
| [ZONA 1: BARRA DE STATUS DE REDE & AIR-GAP SWITCH]                                |
|  🔴 STATUS: ONLINE (wlan0, enp3s0)        [ Desligar Rede (Modo Offline) ]        |
+-----------------------------------------------------------------------------------+
| [ZONA 2: CONFIGURAÇÃO DE ENTROPIA & PASSPHRASE]                                   |
|  Tamanho: (•) 12 Palavras  ( ) 24 Palavras   |  Entropia: [ Automática (OS) v ]   |
|  [x] Ativar BIP39 Passphrase (25ª palavra)                                        |
|      Passphrase: [ •••••••••••• ] [👁]   Confirmar: [ •••••••••••• ]              |
|                                                                                   |
|                        [ ⚡ GERAR NOVA CARTEIRA BIP84 ]                           |
+-----------------------------------------------------------------------------------+
| [ZONA 3: ÁREA DE RESULTADOS (TABELA DUAL + PAINEL WATCH-ONLY)]                    |
|  +---------------------------------------+  +----------------------------------+  |
|  | TABELA MNEMÔNICA (COLD STORAGE)       |  | ARTEFATOS PÚBLICOS (WATCH-ONLY)  |  |
|  | Pos | Palavra  | Cód. 1-2048 | Binário|  | Master Fingerprint: [ 73c5da0a ] |  |
|  | 01  | abandon  | 0001        | 000... |  | Path: m/84'/0'/0'                |  |
|  | 02  | ability  | 0002        | 000... |  |                                  |  |
|  | ... | ...      | ...         | ...    |  |      [ QR CODE DA ZPUB ]         |  |
|  |     (Tabela em formato Markdown GFM)    |  | [ GRÁFICO RADAR (6 MÉTRICAS) ]   |  |
|  |                                       |  | [ BANNER NOTA DE SAÚDE (0–100) ] |  |
|  | [ 👁 Ocultar / Revelar Tabela ]       |  | Endereço #0: bc1qcr8te4kr609...  |  |
|  +---------------------------------------+  +----------------------------------+  |
+-----------------------------------------------------------------------------------+
| [ZONA 4: BARRA DE AÇÕES, VALIDAÇÃO & SANITIZAÇÃO]                                 |
|  [ 1. Validar Backup (Obrigatório) ]  [ 2. Exportar Cold ]  [ 3. Exportar JSON ]  |
|                                                 [ 🧹 Limpar RAM & Religar Rede ]  |
+-----------------------------------------------------------------------------------+
