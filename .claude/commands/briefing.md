---
description: Briefing operacional diário — somente itens acionáveis
---

# /briefing

Aceitar também a grafia `/breafing`.

Antes de tudo: ler `AGENTS.md` e `CLAUDE.md` por completo e rodar
`git status --short --branch`.

## Passo 0 — Fechar o dia anterior (se ainda não foi fechado)

Antes de qualquer outro passo, conferir se o **dia útil anterior** já foi fechado: procurar, no bloco de pendências do `CLAUDE.md` do `jarvis-crm`, a linha `Fechamento DD/MM` daquela data (fim de semana e feriado sem expediente não exigem fechamento). Se **não** foi fechado, rodar o `/fechar-dia` daquele dia **na íntegra** (agenda + notas do Gemini, varredura de follow-ups e WhatsApp, conferência dos aportes, consolidação e commit + push) e só depois seguir com o briefing de hoje. Regra do Rafael (25/11/2026): "sempre feche o dia anterior no iniciar dia se não tiver fechado".

## Passo 1 — Saldos

Se houver planilha nova de saldos ("Listagem de clientes.xlsx", pasta "Saldo em
conta" do Drive AUVP):

1. Regravar `Dashboard/db/financeiro.json`.
2. Criar `Dashboard/db/saldos/YYYY-MM-DD.json` com a **data real do snapshot**.
3. Validar e publicar (commit + push).

Sem planilha nova: seguir com os saldos correntes de `financeiro.json` e dizer
de quando é o último snapshot.

## Passo 1b — Aplicados do dia anterior (Jamel)

Regra do Rafael (02/12/2026): não esperar tabela por tabela. Com o snapshot de saldos
de hoje gravado, apurar o que foi aplicado no dia útil anterior (D-1):

1. Jamel `get_nnm_diario_por_conta` (`escopo="consultor:d6783b92-2a09-4844-b5ea-4a2ace6406e1"`,
   `periodo="personalizado"`, `de`=`ate`=D-1) → salvar o JSON.
2. `python3 scripts/aplicados_dia.py <D-1> <nnm.json> <jarvis-crm>/Dashboard/db` →
   aplicado = saldo antes + entradas − saídas − saldo depois, por cliente.
3. Sem aporte lançado: identificar ativos (`get_client_portfolio`, `issue_date` = D-1),
   lançar `Concluído` em D-1, baixar o contato pela cadência e concluir o follow-up
   "Conferir execução" coberto. Só nacional; na dúvida, listar no briefing.

Detalhe completo: passo 1b do `.claude/commands/briefing.md` do jarvis-crm.

Passo 1c — Conferência automática: `python3 scripts/conferir_execucao.py <desde> --aplicar --nnm=<pasta>` (a partir da raiz do jarvis-crm) fecha os follow-ups "Conferir execução" confirmados pelo extrato de saldos e avança os contatos; detalhes no `briefing.md` do jarvis-crm.

Passo 1d — Follow-up de TODOS os aportes do dia anterior pelo Jamel (regra do Rafael, 08/12/2026): depois do 1b/1c, confira cada aporte enviado ou lançado em D-1 no Jamel (`get_client_portfolio`: conta corrente, posições e `issue_date`; `get_nnm_diario_por_conta` se a data-base alcançar D-1) e no saldo da planilha de hoje. Executado → lançar `Concluído`, concluir o follow-up e **atualizar o contato (último contato e próximo contato pela régua, N1/N2 +15, N3 +30, dia útil, máx. 5 por dia) sempre que o aporte for concluído**; parcial → manter aberto com o valor executado; sem aceite → manter para hoje e listar no briefing. Jamel defasado: declarar e usar o saldo da planilha. Detalhe no `briefing.md` do jarvis-crm.

## Passo 2 — Levantar o acionável

A base e as regras vivas ficam no repositório `jarvis-crm` (`Dashboard/db/`,
`AGENTS.md`); em divergência, as de lá prevalecem.

Ler a base e apurar apenas estes blocos:

0. **Follow-ups** — `activities.json` com `tipo:"Follow-up"` abertos:
   atrasados, hoje e amanhã, no topo. Antes de listar, ler o WhatsApp do
   cliente (conector Jamel Street) e fechar o que já foi resolvido desde o
   fechamento de ontem ("feito", "aceitei", "aprovados") — se for aporte,
   registrar em `contributions.json` e avançar o contato.
1. **Saldo alto em conta** — saldo `> 3% do PL` **e** `> R$ 10.000`.
2. **Vencimentos de RF próximos.**
3. **Aniversários.**
4. **Contatos vencidos / hoje / próximos** (`proximoContato` em `clients.json`).
5. **Agenda** (`meetings.json` + Calendar, se disponível).
6. **Demandas concretas** em aberto (`activities.json`).

## Passo 3 — Saída

Formato: lista por bloco, uma linha por item, cliente + fato + ação sugerida.
Omitir blocos vazios — não escrever "nada a reportar" para cada um.

### Regras de corte

- **Só o acionável.** Nada de monitoramento passivo.
- Item sem ação clara **não entra**.
- Não repetir item já tratado no dia.

### Bloqueios

WhatsApp (conector Jamel Street), Calendar ou Drive indisponíveis: **declarar o bloqueio explicitamente**
no topo do briefing e seguir com o que a base permite. Nunca preencher a lacuna
com suposição.

## Passo 4 — Fechamento

Se algo foi alterado e publicado, informar o **hash do commit**.
