# Especificação Técnica: Gerador Offline de Carteiras Bitcoin (BIP84 + Índices Numéricos)

## 1. Visão Geral e Objetivo
Desenvolver uma aplicação desktop nativa, auditável e 100% offline para geração determinística de carteiras Bitcoin no padrão **BIP84 (Native SegWit — `bc1q...`)**, inspirada no motor criptográfico do repositório `iancoleman/bip39`.

O sistema foi projetado para facilitar o backup físico durável (gravação em chapas de aço inoxidável/titânio) ao traduzir a *Seed Phrase* em **índices numéricos padronizados (`0001` a `2048`)**, acompanhados de um documento imprimível da tabela oficial BIP39 e de controles ativos de isolamento de rede (*Air-Gap Switch*) para sistemas Linux.

---

## 2. Arquitetura e Stack Tecnológica Sugerida

### Opção A: Python (Foco em Auditabilidade Rápida e Portabilidade)
* **Linguagem:** Python 3.10+
* **Interface Gráfica (GUI):** `tkinter` (nativo, zero dependências de UI externas).
* **Motor Criptográfico:** `embit` ou `bip-utils` (evita implementação manual de primitivas criptográficas; validado contra vetores do `iancoleman/bip39`).
* **Exportação & QR Code:** `qrcode` + `Pillow` (exibição em tela) e geração de HTML/CSS estático auto-contido para impressão em PDF/papel sem dependências pesadas.

### Opção B: Rust (Foco em Binário Único, Segurança de Memória e Zero Runtime)
* **Linguagem:** Rust (Edition 2021+)
* **Interface Gráfica (GUI):** `eframe` / `egui` (interface leve e imediata).
* **Motor Criptográfico:** Crates `bip39`, `bitcoin` (BIP32/BIP84) e `zeroize` (limpeza garantida de segredos na RAM).
* **Exportação & QR Code:** Crate `qrcode` + gerador HTML/PDF embarcado.

---

## 3. Controle de Rede e Segurança Operacional (Linux Air-Gap Guard)

Para mitigar riscos de vazamento durante a geração das chaves, o aplicativo integra um painel de controle de conectividade no topo da interface:

### 3.1. Monitoramento de Estado em Tempo Real
* Leitura contínua de `/sys/class/net/<interface>/operstate` (ignorando `lo`) e status do `nmcli networking`.
* **Banner de Alerta (ONLINE):** Exibido em vermelho quando qualquer interface Ethernet/Wi-Fi está ativa (`up`), listando as interfaces detectadas.
* **Banner Seguro (OFFLINE / AIR-GAP):** Exibido em verde quando todas as interfaces físicas estão derrubadas e os rádios bloqueados.

### 3.2. Controles de Hardware/Driver
* **Botão `Desligar Rede (Modo Offline)`:**
  * Executa `nmcli networking off` e `rfkill block all` (corta cabo, Wi-Fi e Bluetooth no kernel).
  * *Fallback de permissão:* Utiliza `pkexec` (Polkit gráfico nativo) caso o usuário atual não possua privilégios de rede sem senha.
* **Botão `Religar Rede`:**
  * **Trava de Interlock:** Antes de reativar a rede, o sistema obriga a execução da rotina de **Sanitização de Memória** (limpa variáveis da seed/passphrase da RAM, reseta a tela e limpa o clipboard do sistema operacional).
  * Executa `rfkill unblock all` e `nmcli networking on`.
* **Bloqueio de Geração:** O botão `Gerar Nova Seed` permanece desabilitado enquanto o sistema estiver online (com opção de desbloqueio manual sinalizada como *"Modo Teste/Simulação"*).

---

## 4. Requisitos Funcionais da Interface (GUI)

### 4.1. Configuração de Entropia e Derivação
* **Tamanho da Seed:** Seletor `[ 12 palavras (128 bits) | 24 palavras (256 bits) ]`.
* **Fonte de Entropia:**
  * **Automática:** CSPRNG do kernel (`/dev/urandom` via `secrets.token_bytes` ou `OsRng`).
  * **Híbrida / Manual (Opcional):** Campo para inserir entropia externa (ex: sequência de lançamentos de dados/moedas) combinada via `SHA-256` com a entropia do sistema, eliminando confiança cega no gerador de números aleatórios.
* **Caminho de Derivação Fixo:** `m/84'/0'/0'` (Bitcoin Mainnet — Native SegWit).
* **Controle de BIP39 Passphrase ("25ª Palavra"):**
  * Toggle `[ ] Ativar BIP39 Passphrase`.
  * Quando ativo, exibe dois campos (*Passphrase* e *Confirmar Passphrase*) com botão de mostrar/ocultar caracteres e alerta de que a passphrase **não** será salva nos arquivos de backup.

### 4.2. Visualização Tabular (Texto + Numérico + Binário)
A seed gerada deve ser apresentada em uma tabela clara contendo:
1. **Posição:** `01` a `12` (ou `24`).
2. **Palavra BIP39:** Palavra oficial em inglês.
3. **Índice Padrão 1-based (`0001` a `2048`):** Padrão comercial para chapas de aço (`0001 = abandon`, `2048 = zoo`).
4. **Índice Técnico 0-based (`0000` a `2047`):** Índice real do array de 11 bits.
5. **Binário (11 bits):** Representação `0` e `1` (útil para gravação por punção/furos em placas metálicas).

### 4.3. Teste de Sanidade (Validação de Backup)
* Os botões de exportação ficam bloqueados até que o usuário passe por um modal de verificação: a tela oculta a seed gerada e solicita o preenchimento de **3 posições aleatórias** (aceitando tanto a palavra quanto o código `0001–2048`) e, se aplicável, a confirmação da *Passphrase*.

### 4.4. Modo Auditoria / Recuperação Inversa
* Aba secundária onde o usuário pode digitar uma lista de índices numéricos (`0001–2048`) ou palavras + passphrase para reconstruir a carteira, verificar o *Master Fingerprint* e validar a derivação contra vetores de teste do `iancoleman/bip39`.

---

## 5. Artefatos Exportáveis (Separação Cold vs. Watch-Only)

O aplicativo divide estritamente os dados gerados em dois grupos:

### Grupo A: Zona Fria / Segredo Absoluto (Impressão Offline / Transcrição)
1. **Ficha de Backup da Carteira (`cold_backup_<fingerprint>.html`):**
   * Metadados: Data de geração, versão do software e **Master Fingerprint** (ex: `[a1b2c3d4]`).
   * Indicador de segurança: `BIP39 Passphrase Ativada: [ SIM / NÃO ]` (nunca exibe ou imprime a passphrase).
   * Tabela completa: `Posição | Palavra | Código (0001-2048) | Binário 11-bits`.
   * Lista dos **5 primeiros endereços de recebimento** (`m/84'/0'/0'/0/0` a `.../4`) para conferência visual futura sem expor chaves privadas.
2. **Tabela de Referência BIP39 (`bip39_wordlist_0001_2048.html`):**
   * Documento independente, formatado em 8 colunas compactas para caber em 1 folha A4 (frente e verso) com fonte monoespaçada de alta legibilidade.
   * Mapeia `0001 = abandon` até `2048 = zoo`.
   * Exibe no cabeçalho o **Hash SHA-256 oficial da wordlist inglesa** (`2f5eed53a4727b45882c0185604b86d97f718c90261b053c30b569f510832465`) para verificação de integridade.

### Grupo B: Zona Pública / Watch-Only (Transferência para PC Online)
1. **QR Code Dinâmico na Tela:**
   * Exibe o QR Code da **`zpub`** (e opcionalmente do *Output Descriptor*) diretamente na tela para leitura via webcam no **Sparrow Wallet** ou **Electrum**, dispensando o trânsito de pendrives.
2. **Arquivo JSON de Importação (`watch_only_<fingerprint>.json`):**
   ```json
   {
     "label": "Cold_Vault_BIP84",
     "network": "mainnet",
     "script_type": "p2wpkh",
     "master_fingerprint": "a1b2c3d4",
     "derivation_path": "m/84'/0'/0'",
     "xpub": "zpub6r...",
     "output_descriptor": "wpkh([a1b2c3d4/84'/0'/0']xpub6C.../0/*)",
     "verification_addresses": [
       { "index": 0, "path": "m/84'/0'/0'/0/0", "address": "bc1q..." },
       { "index": 1, "path": "m/84'/0'/0'/0/1", "address": "bc1q..." },
       { "index": 2, "path": "m/84'/0'/0'/0/2", "address": "bc1q..." }
     ]
   }
