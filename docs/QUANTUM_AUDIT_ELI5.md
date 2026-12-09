# 🛡️ Auditoria de Exposição Quântica & Reuso de Endereços (ELI5)

> **Resumo em uma frase:** No Bitcoin, um endereço novo que **nunca gastou** é protegido por **dois cadeados** (`secp256k1` + `HASH160`). Quando você gasta dele uma vez, o primeiro cadeado é aberto para o mundo ver — e reutilizar esse endereço deixa seus fundos mais expostos a futuros computadores quânticos.

![Auditoria Quântica no SeedAegis](screenshots/06_Quantum_Risk_Audit.png)

---

## 1. Explicando Como se Você Tivesse 5 Anos (ELI5)

Imagine que cada endereço `bc1q...` da sua carteira é um **cofre trancado com uma caixa opaca por fora** (`HASH160`):

1. **Quando você só RECEBE moedas** em um endereço novo, ninguém na internet sabe como é a fechadura (sua *chave pública*). As pessoas só veem a caixa fechada (`bc1q...`). Mesmo um computador quântico superpoderoso não consegue quebrar o que não consegue enxergar!
2. **Quando você GASTA moedas** daquele endereço pela primeira vez, você precisa mostrar a fechadura (*chave pública*) na blockchain para provar que tem a chave.
3. **Se você deixar sobra ou mandar mais moedas para esse mesmo endereço já gasto (reuso)**, a fechadura continua exposta para sempre. Um computador quântico futuro (Algoritmo de Shor) poderia tentar calcular a chave privada a partir dessa fechadura visível.
4. **A solução simples:** nunca reutilize endereços e, se algum endereço já gasto ainda tiver saldo, **mova essas moedas para um endereço ⚪ Virgem** — assim a proteção da caixa opaca (`HASH160`) volta imediatamente!

---

## 2. Por que Existe uma Tarja Vermelha (Área Quente)?

O SeedAegis foi feito para ser um cofre **100% offline**, mas conferir saldos e UTXOs exige olhar a blockchain na internet. Para impedir erros humanos:

- **Tarja Vermelha (`HOT / ONLINE AREA`):** avisa de forma inequívoca que esta aba consulta a internet (via `mempool.space`, `blockstream.info`, seu próprio nó Esplora ou Tor) usando **exclusivamente sua `zpub` pública** (que só enxerga saldos, nunca gasta).
- **Trava de Memória RAM:** se você tiver acabado de gerar ou recuperar uma seed na memória, o SeedAegis **bloqueia a entrada nesta aba** e exige que você digite **`BITCOIN`** para apagar a RAM e a área de transferência antes de continuar.

---

## 3. O que Cada Estado e Cor Significa na Conferência

Ao clicar em **`Query Blockchain (zpub)`**, o app deriva primeiro **50 endereços principais (`MAIN 0/*`)** e **50 endereços de troco (`CHANGE 1/*`)** (ajustável no seletor) e calcula imediatamente a **Saúde da Entropia da `zpub`** (M5 NAF + M6 Dispersão). Depois, consulta endereço por endereço (parando após **3 vazios consecutivos** em cada ramo):

| Estado | Significado ELI5 | Ação Recomendada |
|---|---|---|
| ⏳ **Pending** | Ainda na fila para ser conferido. | Aguardar. |
| 🔍 **Checking…** | Sendo consultado agora na blockchain (linha em **negrito** + auto-scroll). | Acompanhar o LED piscando. |
| 🔴 **Critical** | Já gastou antes (chave pública exposta) **e ainda tem saldo**. | **Mover o saldo total** para um endereço ⚪ Virgem sugerido. |
| 🟡 **Exposed Empty** | Já gastou antes (chave pública exposta), mas está com `0 sats`. | **Nunca reutilize** este endereço. |
| 🟢 **Protected** | Tem saldo e **nunca gastou** (`HASH160` intacto). | Seguro! Quando gastar no futuro, evite deixar troco no mesmo endereço. |
| ⚪ **Virgin** | Nunca foi usado na blockchain. | **Destino seguro** para receber ou consolidar fundos. |
| ⏭ **Skipped** | Pulado após 3 endereços vazios consecutivos no ramo. | Economiza tempo e privacidade. |

---

## 4. Especificação Técnica da Tela

A estrutura completa extraída do screenshot está documentada em [`docs/ui/quantum_audit_spec.json`](ui/quantum_audit_spec.json).
