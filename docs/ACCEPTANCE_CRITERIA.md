# Critérios de Aceitação — Gerador Offline de Carteiras Bitcoin (BIP84)

Este documento define os requisitos verificáveis para considerar a aplicação pronta para uso em custódia offline (*Cold Storage*).

---

## CA-01: Determinismo Criptográfico e Compatibilidade (BIP39 / BIP84)
* **Dado** que o usuário insira o mnemônico de teste oficial (`abandon abandon ... about`) sem *passphrase*,
* **Quando** a derivação padrão **BIP84 (`m/84'/0'/0'`)** for executada,
* **Então** o sistema deve gerar exatamente os mesmos valores da ferramenta oficial `iancoleman/bip39`:
  * **Master Fingerprint:** `73c5da0a`
  * **Account Extended Public Key (`zpub`):** `zpub6rFR7y4Q2AijBEqTUquhVz398htDFrtymD9xYYfG1m4wAcvPhXNfE3EfH1r1ADqtfSdVCToUG868RvUUkgDKf31mGDtKsAYz2oz2AGutZYs`
  * **Endereço Índice 0 (`m/84'/0'/0'/0/0`):** `bc1qcr8te4kr609gcawutmrza0j4xv80jy8z306fyu`
* **E** ao ativar o toggle de **BIP39 Passphrase** com o valor `"TREZOR"`, o *Master Fingerprint* deve mudar deterministicamente para `b4e3f5ed`, a `zpub` para `zpub6rXDN3yuixCtvAyzKn3uWLDr8qXKEQ2orduEL5AAysdHZmuPVUL2vbMQDEhp8L9hRsgM8J8idDNPdZjrob8R5e7x7UoYXVdfjDG96TLa7La` e o endereço índice 0 para `bc1qv5rmq0kt9yz3pm36wvzct7p3x6mtgehjul0feu`.

---

## CA-02: Integridade da Wordlist e Indexação Numérica (0001–2048)
* **Dado** o dicionário de palavras em inglês embarcado na aplicação e no documento de referência exportado,
* **Quando** o cálculo de integridade e mapeamento de índices for verificado,
* **Então** o hash **SHA-256** da lista completa (2048 palavras separadas por `\n`) deve ser idêntico ao padrão BIP39:
  * `2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda`
* **E** a indexação exibida na interface e na ficha de backup deve seguir estritamente o padrão comercial **1-based**:
  * Posição `0001` = `abandon` (Binário: `00000000000`)
  * Posição `2048` = `zoo` (Binário: `11111111111`)

---

## CA-03: Controle de Rede Linux (Air-Gap Switch e Interlock)
* **Dado** que o sistema está sendo executado em um ambiente Linux com NetworkManager (`nmcli`) e `rfkill`,
* **Quando** o usuário acionar o botão **"Desligar Rede (Modo Offline)"**,
* **Então** todas as interfaces Ethernet, Wi-Fi e Bluetooth devem ser desativadas, o banner superior deve mudar para verde (**AIR-GAP ATIVO — OFFLINE**) e o botão **"Gerar Nova Seed"** deve ser destravado.
* **E** quando o usuário clicar em **"Religar Rede"** enquanto houver uma seed ou passphrase carregada na sessão, o sistema deve **bloquear a reativação** ou exigir/executar automaticamente a limpeza da memória RAM e do *clipboard* antes de restabelecer a conexão.

---

## CA-04: Validação Obrigatória de Transcrição (Teste de Sanidade)
* **Dado** que uma nova seed (12 ou 24 palavras) foi gerada na tela,
* **Quando** o usuário tentar exportar os artefatos de backup,
* **Então** os botões de exportação devem permanecer bloqueados até que o usuário preencha corretamente **3 posições aleatórias** solicitadas pelo sistema (aceitando tanto a palavra quanto o índice `0001–2048`) e confirme a *Passphrase* (caso o toggle esteja ativo).

---

## CA-05: Isolamento entre Artefatos Cold e Watch-Only
* **Dado** que a validação de backup foi concluída e os arquivos foram exportados,
* **Quando** o conteúdo do pacote público (**`watch_only_<fingerprint>.json`** e **QR Code da `zpub`**) for inspecionado,
* **Então** ele deve conter exclusivamente dados públicos (`master_fingerprint`, `derivation_path`, `zpub`, `output_descriptor` e endereços `bc1q...`), sendo **estritamente proibido** conter qualquer palavra da seed, índice numérico, `passphrase`, `xprv`, `zprv` ou chave privada `WIF`.
* **E** a ficha de backup frio (**`cold_backup_<fingerprint>.html`**) deve indicar apenas `Passphrase Ativada: SIM/NÃO`, jamais imprimindo o texto da passphrase no documento.

---

## CA-06: Documento Imprimível da Tabela BIP39
* **Dado** a opção de exportar o documento de referência da wordlist,
* **Quando** o arquivo **`bip39_wordlist_0001_2048.html`** for gerado e aberto para impressão,
* **Então** todas as 2048 palavras numeradas de `0001` a `2048` devem estar organizadas em colunas compactas e legíveis, exibindo o hash SHA-256 de verificação no cabeçalho para auditoria futura sem dependência de software.
