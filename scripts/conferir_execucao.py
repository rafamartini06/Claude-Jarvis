"""Conferência automática de execução: fecha follow-ups "Conferir execução" pelo extrato de saldos do BTG.

Uso (a partir da raiz do jarvis-crm):
    python3 <Claude-Jarvis>/scripts/conferir_execucao.py <AAAA-MM-DD desde> [--aplicar] [--nnm=PASTA] [Dashboard/db]

Regra: para cada follow-up aberto com acao "Conferir execução" e valor em R$, soma as quedas de saldo
do cliente nos snapshots de saldos a partir de <desde> (cada snapshot X traz o fechamento de X-1).
Com --nnm=PASTA (arquivos nnm_AAAA-MM-DD.json no formato {"rows":[...]} do get_nnm_diario_por_conta) o
aplicado do dia é saldo antes + entradas - saídas - saldo depois (depósito no mesmo dia não mascara a aplicação).
Executado entre 95% e 130% do valor => confirmado pelo extrato; acima de 130% => ambíguo (o saldo caiu por
outros motivos; conferir no Jamel); abaixo de 95% => parcial. Sem --aplicar só lista.
Com --aplicar: marca o follow-up como Concluído (conclusao = data de hoje, evidência no proximoPasso)
e avança o contato do cliente (último = data da última queda; próximo = cadência N1/N2 +15, N3 +30,
dia útil, sem feriado, máx. 5 clientes por dia).
Não lança o aporte em contributions.json: isso exige os ativos (Jamel) ou a tabela do Rafael.
Limite: a queda de saldo ignora depósito no mesmo dia (use o NNM do Jamel para refinar) e resgate de
origem; valor parcial (< 95%) fica como está, com o percentual executado no relatório.
"""
import collections, datetime, json, os, re, sys, unicodedata

args = [a for a in sys.argv[1:] if not a.startswith('--')]
NNM_DIR = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--nnm=')), None)
APLICAR = '--aplicar' in sys.argv
desde = args[0]
DB = args[1] if len(args) > 1 else 'Dashboard/db'
HOJE = datetime.date.today()
ALIAS = {'Caio Favero': ['FAVERO LEME EMPREEDIMENTOS']}  # fichas cujo nome no BTG é outro
MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
FERIADOS = {datetime.date(2026, 12, 25), datetime.date(2027, 1, 1)}


def norm(s):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().upper()).strip()


def rd(p):
    return open(os.path.join(DB, p), encoding='utf-8').read().split('\n')


def load(p):
    return [json.loads(l.rstrip().rstrip(',')) for l in rd(p) if l.startswith('{')]


def edit(p, pred, fn):
    ls = rd(p)
    for i, l in enumerate(ls):
        s = l.rstrip(); c = s.endswith(','); core = s[:-1] if c else s
        if core.startswith('{'):
            o = json.loads(core)
            if pred(o):
                fn(o); ls[i] = json.dumps(o, ensure_ascii=False, separators=(',', ':')) + (',' if c else '')
    open(os.path.join(DB, p), 'w', encoding='utf-8').write('\n'.join(ls))


def valor(s):
    m = re.search(r'R\$\s*([\d\.]+,\d{2})', s or '')
    return float(m[1].replace('.', '').replace(',', '.')) if m else 0.0


def fmt(d):
    return f'{d.day} de {MES[d.month-1]} de {d.year}'


snaps = sorted(f[:-5] for f in os.listdir(os.path.join(DB, 'saldos')) if f.endswith('.json') and f[:-5] >= desde)
saldos = {s: collections.defaultdict(float) for s in snaps}
for s in snaps:
    for o in load(f'saldos/{s}.json'):
        saldos[s][re.sub(r'\s+', ' ', norm(o['nome']).split(' E/OU ')[0])] += o['saldo']


def chaves(cliente):
    base = [norm(cliente).split(' E/OU ')[0]] + [norm(a) for a in ALIAS.get(cliente, [])]
    ks = set()
    for k in saldos[snaps[-1]]:
        if any(k.startswith(b) or b.startswith(k) for b in base):
            ks.add(k)
    return ks


entr = collections.defaultdict(lambda: collections.defaultdict(float))  # data do snapshot -> chave -> entradas líquidas do dia anterior
if NNM_DIR:
    for s in snaps:
        f = os.path.join(NNM_DIR, f'nnm_{(datetime.date.fromisoformat(s) - datetime.timedelta(days=1)).isoformat()}.json')
        if os.path.exists(f):
            for r in json.load(open(f, encoding='utf-8')).get('rows', []):
                entr[s][re.sub(r'\s+', ' ', norm(r['client_name']).split(' E/OU ')[0])] += (r.get('client_in') or 0) + (r.get('client_out') or 0)

rel = []
for fu in load('activities.json'):
    if fu.get('tipo') != 'Follow-up' or fu.get('status') == 'Concluído' or fu.get('acao') != 'Conferir execução':
        continue
    alvo = valor(fu.get('valor'))
    ks = chaves(fu.get('cliente', ''))
    if not alvo or not ks:
        continue
    quedas, ultima = 0.0, None
    for a, b in zip(snaps, snaps[1:]):
        d = sum(saldos[a][k] - saldos[b][k] for k in ks)
        d += sum(v for kk, v in entr[b].items() if any(kk.startswith(k) or k.startswith(kk) for k in ks))
        if d > 1000:
            quedas += d; ultima = b
    pct = quedas / alvo
    rel.append((fu, alvo, quedas, pct, ultima))
    print(f'{fu["cliente"][:30]:30} alvo R$ {alvo:>11,.2f} | saldo caiu R$ {quedas:>11,.2f} ({pct*100:5.1f}%) | '
          + ('CONFIRMADO' if 0.95 <= pct <= 1.3 else 'AMBÍGUO (queda >> valor)' if pct > 1.3 else 'parcial' if quedas else 'sem queda') + f' | {fu["nome"][:50]}')

if APLICAR:
    clients = load('clients.json')
    cnt = collections.Counter(c['proximoContato'] for c in clients)
    by = {c['nome']: c for c in clients}
    for fu, alvo, quedas, pct, ultima in rel:
        if not 0.95 <= pct <= 1.3:
            continue
        dia = datetime.date.fromisoformat(ultima) - datetime.timedelta(days=1)  # snapshot X = fechamento de X-1
        txt = (f'Concluído em {HOJE:%d/%m/%Y} pela conferência automática: o saldo BTG do cliente caiu R$ {quedas:,.2f} '
               f'({pct*100:.0f}% do valor) até o fechamento de {dia:%d/%m}. | ')
        edit('activities.json', lambda o, n=fu['nome']: o.get('tipo') == 'Follow-up' and o['nome'] == n,
             lambda o, t=txt: o.update(status='Concluído', conclusao=f'{HOJE:%d/%m/%Y}', proximoPasso=t + o.get('proximoPasso', '')))
        c = by.get(fu['cliente'])
        if c:
            cnt[c['proximoContato']] -= 1
            d = dia + datetime.timedelta(days=30 if c['nivel'] == 'N3' else 15)
            while d.weekday() >= 5 or d in FERIADOS or cnt[fmt(d)] >= 5:
                d += datetime.timedelta(days=1)
            cnt[fmt(d)] += 1
            edit('clients.json', lambda o, n=c['nome']: o['nome'] == n,
                 lambda o, d=d, dia=dia: o.update(ultimoContato=fmt(dia), proximoContato=fmt(d)))
            print(f'  -> {c["nome"]}: último contato {fmt(dia)}, próximo {fmt(d)}')
