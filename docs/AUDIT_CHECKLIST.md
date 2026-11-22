# Roteiro de Auditoria e Validação — Gerador Offline BIP84

Este documento estabelece o protocolo obrigatório de auditoria para validar a integridade do código, a precisão criptográfica, o isolamento de rede e a legibilidade dos backups gerados antes do uso em produção (*Mainnet*).

---

## 1. Auditoria de Código-Fonte e Dependências (Supply Chain)

- [ ] **Revisão Estática de Rede (Code Audit):**
  - Buscar no código-fonte por qualquer importação ou chamada de rede externa (`requests`, `urllib`, `socket`, `http.client`, `reqwest`, `hyper`).
  - Confirmar que **nenhuma** biblioteca faz telemetria, verificação de atualização ou consulta de saldo online.
- [ ] **Auditoria do Gerador de Entropia:**
  - Verificar se a entropia automática utiliza exclusivamente o CSPRNG do kernel (`secrets.token_bytes` / `os.urandom` em Python ou `OsRng` / `getrandom` em Rust), proibindo o uso de `random` padrão ou timestamps.
- [ ] **Verificação da Wordlist Embarcada:**
  - Extrair a lista de palavras utilizada pelo programa e executar via terminal Linux:
    ```bash
    sha256sum bip39_english.txt
    ```
  - Confirmar se o resultado é exatamente:
    `2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda`

---

## 2. Auditoria Criptográfica Cruzada (Oráculo Ian Coleman)

Realizar este teste em uma máquina **100% offline** utilizando uma seed fictícia conhecida (ex: 12x `abandon`... `about`) e uma seed aleatória de teste gerada pelo próprio app:

- [ ] **Teste Sem Passphrase:**
  1. Inserir a seed gerada pelo seu aplicativo na cópia offline oficial do `bip39-standalone.html` (Ian Coleman).
  2. Selecionar `BTC - Bitcoin` e clicar na aba **`BIP84`**.
  3. Validar caractere por caractere:
     - [ ] **Master Fingerprint** idêntico (`[xxxxxxxx]`).
     - [ ] **Account Extended Public Key (`zpub...`)** idêntica.
     - [ ] **Endereço `m/84'/0'/0'/0/0` (`bc1q...`)** idêntico.
     - [ ] **Endereço `m/84'/0'/0'/0/4` (`bc1q...`)** idêntico.
- [ ] **Teste Com BIP39 Passphrase:**
  1. Ativar o toggle de *Passphrase* e inserir uma senha de teste (ex: `Teste#2026!`).
  2. Repetir o cruzamento no `bip39-standalone.html` e confirmar que o **Master Fingerprint**, a **`zpub`** e os endereços **`bc1q...`** mudaram e continuam 100% idênticos entre as duas ferramentas.
- [ ] **Auditoria do Mapeamento Numérico (`0001–2048`):**
  - Pegar 3 palavras aleatórias da seed gerada e conferir manualmente no arquivo `bip39_wordlist_0001_2048.html` se o índice impresso bate com a posição real da palavra (garantindo ausência de erro *off-by-one*).

---

## 3. Auditoria de Isolamento e Segurança Operacional (Linux)

- [ ] **Teste do Air-Gap Switch:**
  1. Com o Wi-Fi e/ou cabo de rede conectados, abrir o aplicativo e confirmar que o banner superior exibe **ONLINE (RISCO)** e bloqueia a geração.
  2. Clicar em **"Desligar Rede (Modo Offline)"**.
  3. Validar no terminal externo:
     ```bash
     nmcli networking && rfkill list && ip -br addr
     ```
  4. Confirmar que `nmcli` retorna `disabled`, os rádios estão `Soft blocked: yes` e nenhuma interface possui IP roteável.
- [ ] **Teste de Sanitização de Memória (Interlock):**
  1. Gerar uma seed de teste e copiar algum dado para a área de transferência (*clipboard*).
  2. Clicar em **"Religar Rede"**.
  3. Confirmar que o app limpa a tela, zera as variáveis da sessão e limpa o *clipboard* (`Ctrl+V` não cola mais nenhum dado sensível) **antes** de reativar o `nmcli`.

---

## 4. Auditoria dos Artefatos Exportados

### 4.1. Pacote Público (`watch_only_<fingerprint>.json` e QR Code)
- [ ] Abrir o arquivo JSON gerado em um editor de texto e inspecionar todas as chaves:
  - [ ] Contém `master_fingerprint`, `derivation_path` (`m/84'/0'/0'`), `xpub` (`zpub...`) e `verification_addresses`.
  - [ ] **Zero vazamentos:** Confirmar ausência total de palavras da seed, índices numéricos, `passphrase`, `xprv`, `zprv` ou chaves `WIF`.
- [ ] **Teste de Importação Watch-Only (Sparrow Wallet / Electrum):**
  1. Levar apenas o JSON (ou ler o QR Code via webcam) para um computador online.
  2. Importar a carteira como *Watch-Only* no Sparrow ou Electrum.
  3. Verificar se o **Master Fingerprint** exibido pela carteira online e os **5 primeiros endereços de recebimento (`bc1q...`)** batem exatamente com os impressos na ficha offline.

### 4.2. Pacote Frio (`cold_backup_<fingerprint>.html` e Tabela Wordlist)
- [ ] Verificar na ficha impressa que o campo `BIP39 Passphrase Ativada` mostra apenas `SIM` ou `NÃO` (o texto da passphrase **nunca** deve constar no documento).
- [ ] Confirmar que a impressão da tabela `bip39_wordlist_0001_2048.html` em folha A4 está nítida, sem cortes de margem e com contraste suficiente para leitura sem lupa.

---

## 5. Teste de Recuperação Real (Disaster Recovery Drill)

Antes de transferir valores definitivos para a carteira recém-gerada:

1. **Simulação de Perda Total:** Feche o aplicativo, reinicie a máquina offline (ou apague a carteira de teste do Sparrow/Electrum).
2. **Reconstrução pelo Backup Físico:** Usando **apenas** os números anotados (`0001–2048`), a folha impressa da wordlist e a *passphrase* memorizada/guardada em local separado, recupere a carteira em outra carteira compatível (ex: Electrum offline ou aba *Recuperar/Auditar* do próprio app).
3. **Verificação Final:** Confirme que o endereço `m/84'/0'/0'/0/0` gerado na recuperação é **idêntico** ao primeiro endereço da sua carteira *Watch-Only*.
4. **Teste de Transação (Dust Test):** Envie uma quantia mínima de teste (*dust*), aguarde 1 confirmação na blockchain e valide a assinatura de uma transação de gasto via **PSBT** (assinando offline e transmitindo via Watch-Only online).
