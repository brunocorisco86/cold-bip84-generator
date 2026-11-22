# 🤝 Estratégia de Doações e Financiamento Open-Source (FUNDING & DONATIONS)

Este documento define os canais e as boas práticas de privacidade e segurança para receber apoios financeiros (*donations*) pelo desenvolvimento e manutenção desta ferramenta, alinhados à filosofia **FOSS** (*Free and Open Source Software*) e **Self-Custody**.

---

## 1. Canais de Doação Recomendados (Ordem de Prioridade)

### 1.1. Bitcoin On-Chain (BIP84 / BIP86 — Autocustódia Pura)
* **Por que usar:** Coerência total com o propósito do software, zero censura e zero intermediários.
* **Regra de Ouro de Privacidade (Evitar Reuso de Endereço):**
  * **Nunca** deixe um único endereço estático `bc1q...` fixo no README por anos (isso expõe todo o seu histórico de recebimentos na blockchain pública).
  * **Solução Ideal 1 (Silent Payments — BIP352):** Divulgar um endereço estático **`sp1q...`** (suportado por carteiras como Cake Wallet, Sparrow e Silentium). Quem doa envia para o mesmo código `sp1q...`, mas a blockchain registra um endereço derivado único e privado para cada transação.
  * **Solução Ideal 2 (BTCPay Server Self-Hosted):** Rodar uma instância leve do **BTCPay Server** na sua própria VPS (conectada apenas à sua `zpub` *Watch-Only*, sem chaves privadas no servidor). Ele gera um endereço novo a cada doação e oferece um botão web pronto.

### 1.2. Bitcoin Lightning Network (Micro-doações Instantâneas)
* **Por que usar:** Permite receber *sats* instantaneamente com taxa próxima de zero (ideal para valores entre R$ 5 e R$ 100).
* **Implementação Prática:**
  * **Lightning Address** (ex: `seuuser@getalby.com`, `blink.sv` ou via seu próprio node/LNbits).
  * **Nostr Zaps (NIP-57):** Vincular sua chave pública Nostr (`npub...`) ao projeto, permitindo que usuários enviem *Zaps* diretamente pelos clientes Nostr.

### 1.3. GitHub Sponsors & Open Collective (Apoio Recorrente)
* **GitHub Sponsors:** Ativa o botão nativo **"Sponsor"** no topo do repositório através do arquivo `.github/FUNDING.yml`.
* **Pix (Apoio Local / Brasil):** Uma chave Pix aleatória (EVP) exclusiva para o projeto (evita expor seu CPF ou dados bancários pessoais no repositório público).

---

## 2. Configuração Nativa no GitHub (`.github/FUNDING.yml`)

Crie o arquivo `.github/FUNDING.yml` na raiz do repositório para habilitar o botão oficial de patrocínio na barra lateral do GitHub:

```yaml
# .github/FUNDING.yml
github: [seu-usuario-github]
custom:
  - "bitcoin:sp1q..." # Endereço Silent Payment ou link BTCPay Server
  - "lightning:seuuser@getalby.com"
