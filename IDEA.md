# 💡 IDEA.md — Gerador Offline de Carteiras Bitcoin (BIP84 + Índices Numéricos)

## 1. Visão Geral
O objetivo deste projeto é criar uma ferramenta desktop nativa, simples, auditável e 100% offline para gerar *Seed Phrases* e artefatos criptográficos de Bitcoin no padrão **BIP84 (Native SegWit — `bc1q...`)**, facilitando a custódia própria (*Self-Custody*) sem depender de navegadores web durante o processo de criação.

A lógica criptográfica utiliza como referência e oráculo de validação o projeto open-source **Ian Coleman BIP39** (`https://github.com/iancoleman/bip39`), garantindo compatibilidade universal com carteiras de mercado como **Sparrow Wallet**, **Electrum** e **BlueWallet**.

---

## 2. O Problema que Resolve
* **Complexidade e Risco de Navegador:** Rodar ferramentas web localmente exige cuidados manuais com cache, extensões e estado da rede. Um aplicativo nativo traz controles rígidos de isolamento e limpeza de memória.
* **Fragilidade do Papel:** Anotar palavras cursivas em papel sofre com degradação, umidade e erros de leitura no futuro. Traduzir a seed para **índices numéricos (`0001` a `2048`)** permite a gravação direta em chapas de aço inoxidável (puncionamento ou perfuração) com precisão absoluta.
* **Risco de Erro Humano:** A falta de validação imediata pode fazer com que uma palavra anotada errada ou uma *passphrase* digitada com *typo* só seja descoberta anos depois, resultando na perda irreversível dos fundos.

---

## 3. Pilares da Solução

### 3.1. Padrão Criptográfico Único e Moderno
* **Derivação Fixa:** **BIP84** (`m/84'/0'/0'`) — Native SegWit (`bc1q...`), oferecendo taxas ~40% menores que endereços Legacy e aceitação universal.
* **Suporte a BIP39 Passphrase ("25ª Palavra"):**
  * *Toggle* explícito na interface para ativar/desativar a *passphrase*.
  * Campos duplicados com confirmação e visualização opcional para evitar erros de digitação.
  * Criação natural de carteira isca (*decoy wallet*) quando acessada sem a passphrase.

### 3.2. Representação Dual (Palavras + Índices Numéricos + Binário)
* Cada palavra gerada (12 ou 24 palavras) é exibida com seu respectivo **código numérico de 4 dígitos (`0001` a `2048`)** e **código binário de 11 bits**.
* **Documento de Referência Anexo:** O sistema gera um documento imprimível (formato A4 compacto) contendo as 2048 palavras oficiais numeradas de `0001` a `2048` junto com o hash **SHA-256 oficial** (`2f5eed53...`), permitindo que qualquer pessoa reconstrua a carteira fisicamente mesmo sem acesso a software no futuro.

### 3.3. Segurança Operacional Nativa no Linux (*Air-Gap Switch*)
* **Monitoramento em Tempo Real:** Alerta visual imediato caso haja qualquer interface de rede ativa.
* **Botão "Desligar Rede":** Corta a conectividade via `nmcli networking off` e bloqueia rádios Wi-Fi/Bluetooth no kernel via `rfkill block all`.
* **Botão "Religar Rede" com Interlock:** Obriga a sanitização da memória RAM e limpeza da área de transferência (*clipboard*) antes de reativar os adaptadores de rede.

### 3.4. Separação Estrita de Artefatos (*Cold* vs. *Watch-Only*)
* **Zona Fria (Segredo Absoluto):** Ficha HTML/PDF para impressão offline com a seed numerada, *Master Fingerprint* e endereços de auditoria (nunca imprime a passphrase).
* **Zona Pública (*Watch-Only*):** Exportação de QR Code na tela e arquivo `watch_only.json` contendo apenas a **`zpub`** e os primeiros endereços `bc1q...`, pronto para importar no Sparrow/Electrum em um computador conectado sem jamais expor chaves privadas.

---

## 4. Stack Tecnológica Considerada
* **Caminho A — Python (`tkinter` + `bip-utils` / `embit`):** Desenvolvimento rápido, código facilmente auditable linha a linha e zero dependências externas de interface gráfica.
* **Caminho B — Rust (`eframe`/`egui` + `bip39` + `bitcoin` + `zeroize`):** Compilação em binário único estático, zero *runtime* externo e limpeza garantida de segredos na memória RAM, ideal para rodar a partir de um pendrive *Live Linux*.

---

## 5. Evoluções Futuras (Roadmap Pós-MVP)
* **Entropia Híbrida (Dados Físicos):** Permitir que o usuário jogue dados físicos (D6) ou moedas e combine o resultado via SHA-256 com o CSPRNG do sistema operacional.
* **Modo Auditoria / Recuperação Inversa:** Tela para digitar apenas os índices numéricos (`0001–2048`) e reconstruir o *Master Fingerprint* e a `zpub` para conferência rápida.
* **Suporte a BIP86 (Taproot — `bc1p...`):** Adicionar opção secundária de derivação Taproot conforme a adoção das corretoras avançar.
