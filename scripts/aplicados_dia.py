"""Apura o que foi APLICADO por cliente num dia útil, sem o Rafael mandar tabela por tabela.

Uso (no iniciar dia, a partir da raiz do jarvis-crm ou passando o caminho da base):
    python3 scripts/aplicados_dia.py <AAAA-MM-DD do dia apurado> <nnm.json> [caminho/Dashboard/db]

Fontes:
- Saldos BTG: Dashboard/db/saldos/<arquivo>.json. O arquivo datado X traz o fechamento de X-1
  (validado em 02/12/2026: Lilian, Guilherme, Victor, Danilo). Para apurar o dia D usam-se o
  primeiro snapshot depois de D (saldo final de D) e o último até D (saldo final do dia útil anterior).
- NNM diário por conta do Jamel (get_nnm_diario_por_conta, escopo consultor, de=ate=D), salvo em JSON
  ({"rows":[...]} como o MCP devolve). Só nacional: o internacional não entra.

Conta: aplicado = saldo_antes + entradas - saídas - saldo_depois  (valor positivo = dinheiro que saiu
do saldo em conta para produtos). Proventos, cupons e vencimentos que caem no saldo reduzem o número;
TROCA INTERNA NÃO APARECE: resgate e aplicação no mesmo dia (ex.: Marina Porto 01/12, resgate de CDB
R$ 17.500 + R$ 2.500 do saldo = fundo R$ 20.000) mostram só a parte que saiu do saldo. O número é o
piso do que foi aplicado; o valor do lançamento vem dos ativos identificados no Jamel.
Mostra também: ficha correspondente, se já existe aporte lançado em D, e follow-up "Conferir execução"
aberto do cliente (para baixar). Não grava nada: o lançamento é feito pelo agente seguindo o AGENTS.md.
"""
import datetime, json, os, re, sys, unicodedata

DB = sys.argv[3] if len(sys.argv) > 3 else 'Dashboard/db'
MINIMO = 1000.0


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z ]', ' ', s)).strip()


def load(nome):
    with open(os.path.join(DB, nome), encoding='utf-8') as f:
        txt = f.read()
    try:
        return json.loads(txt)
    except json.JSONDecodeError:
        return [json.loads(l.rstrip().rstrip(',')) for l in txt.splitlines() if l.strip() not in ('[', ']', '')]


def brl(x):
    return ('{:,.2f}'.format(x)).replace(',', 'X').replace('.', ',').replace('X', '.')


def main():
    dia = datetime.date.fromisoformat(sys.argv[1])
    nnm = json.load(open(sys.argv[2], encoding='utf-8'))
    rows = nnm.get('rows', nnm) if isinstance(nnm, dict) else nnm
    snaps = sorted(f[:-5] for f in os.listdir(os.path.join(DB, 'saldos')) if f.endswith('.json'))
    depois = [s for s in snaps if s > dia.isoformat()]
    antes = [s for s in snaps if s <= dia.isoformat()]
    if not depois or not antes:
        raise SystemExit(f'Faltam snapshots de saldo em volta de {dia} (há: {snaps[-3:]})')
    s_ant, s_dep = antes[-1], depois[0]
    A = {norm(o['nome']): o for o in load(f'saldos/{s_ant}.json')}
    B = {norm(o['nome']): o for o in load(f'saldos/{s_dep}.json')}
    fluxo = {}
    for r in rows:
        if r.get('date') == dia.isoformat():
            k = norm(r['client_name'])
            e = fluxo.setdefault(k, [0.0, 0.0, set()])
            e[0] += r.get('client_in', 0) or 0
            e[1] += -(r.get('client_out', 0) or 0)
            e[2].add(r.get('nr_conta', ''))

    def acha(k, base):  # nome do NNM x nome do extrato (conjuntas "E/OU", grafias)
        if k in base:
            return k
        c = [n for n in base if n.startswith(k) or k.startswith(n)]
        return c[0] if len(c) == 1 else None

    fichas = {norm(c['nome']): c['nome'] for c in load('clients.json')}
    contrib = load('contributions.json')
    acts = load('activities.json')
    d_br = f'{dia:%d/%m/%Y}'

    partes = {}  # fichas com mais de um titular ("Mario Porto / Marina ...", "X e/ou Y")
    for k, v in fichas.items():
        for p in re.split(r' / | E OU ', ' / '.join(re.split(r'\s*/\s*', v)).upper()):
            partes.setdefault(norm(p), set()).add(v)

    def ficha_de(n):
        alvo = [norm(x) for x in re.split(r' E/OU | / ', n.upper())]
        for t in [norm(n)] + alvo:
            if t in fichas:
                return fichas[t]
            if len(partes.get(t, ())) == 1:
                return next(iter(partes[t]))
        t = alvo[0]
        pal = t.split()
        c = {v for k, v in partes.items() for v in v if k.split()[:1] == pal[:1] and k.split()[-1:] == pal[-1:]}
        if len(c) != 1:
            c = {v for k, v in partes.items() for v in v if k.split()[:2] == pal[:2]}
        return next(iter(c)) if len(c) == 1 else None

    out = []
    for n in sorted(set(A) | set(B)):
        a, b = A.get(n), B.get(n)
        if not a or not b:
            continue
        k = next((k for k in fluxo if acha(k, {n: 1})), None)
        ent, sai, contas = fluxo.get(k, (0.0, 0.0, set()))
        apl = a['saldo'] + ent - sai - b['saldo']
        if apl < MINIMO:
            continue
        f = ficha_de(b['nome'])
        ja = [x for x in contrib if f and x.get('cliente') == f and x.get('data') == d_br]
        fu = [x for x in acts if f and x.get('cliente') == f and x.get('acao') == 'Conferir execução'
              and x.get('status') != 'Concluído']
        out.append((apl, b['nome'], f, a['saldo'], ent, sai, b['saldo'], b['pat'] - a['pat'], ja, fu, contas))
    print(f'Aplicado em {d_br} (saldos {s_ant} -> {s_dep}; NNM nacional de {dia}) - mínimo R$ {brl(MINIMO)}')
    for apl, nome, f, sa, ent, sai, sd, dpl, ja, fu, contas in sorted(out, reverse=True):
        print(f'\n* {nome}  ->  ficha: {f or "SEM FICHA (ver conta vinculada)"}')
        print(f'  aplicado R$ {brl(apl)} | saldo {brl(sa)} -> {brl(sd)} | entradas {brl(ent)} saídas {brl(sai)} | ΔPL {brl(dpl)}')
        if ja:
            print('  JÁ LANÇADO: ' + '; '.join(x['titulo'] for x in ja))
        for x in fu:
            print(f'  follow-up aberto ({x.get("prazo")}): {x["nome"]} [{x.get("valor", "")}]')
    print(f'\n{len(out)} cliente(s). Identificar os ativos no Jamel (get_client_portfolio: issue_date = {dia}) antes de lançar.')


if __name__ == '__main__':
    main()
