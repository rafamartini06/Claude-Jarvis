"""Contexto do cliente antes de montar aporte: ficha, memórias, resgates, pendências.

Uso (a partir de qualquer pasta):
    python3 scripts/aporte/contexto_cliente.py "<trecho do nome>" [caminho/Dashboard/db]

Imprime o que limita o aporte: liquidez mínima, reservas com destino, ativos que não
podem ser vendidos/comprados, restrições de classe e janelas de calendário.
Fonte: base do jarvis-crm (somente leitura).
"""
import json, re, sys, unicodedata

DB = sys.argv[2] if len(sys.argv) > 2 else '/home/user/jarvis-crm/Dashboard/db'
ALERTA = re.compile(r'liquidez|reserva|resgat|n[aã]o (quer|gosta|comprar|vender|mexer|aplicar)|sem cripto|'
                    r'emerg|aupo11|lftb11|entrada|parcela|im[oó]vel|casa|viagem|restri|evitar|n[aã]o faz', re.I)


def norm(s):
    return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()


def load(nome):
    with open(f'{DB}/{nome}', encoding='utf-8') as f:
        return [json.loads(l.rstrip().rstrip(',')) for l in f if l.strip() not in ('[', ']')]


def main():
    alvo = norm(sys.argv[1])
    clis = [c for c in load('clients.json') if alvo in norm(c.get('nome'))]
    if not clis:
        print('Ficha não encontrada em clients.json'); return
    for c in clis:
        nome = c['nome']; chave = norm(nome)
        print(f'=== {nome} ({c.get("nivel", "")}) ===')
        for k in ('perfil', 'objetivo', 'alertas', 'obs', 'resumo', 'pendencia'):
            if c.get(k):
                print(f'- {k}: {c[k]}')
        if not c.get('perfil') and not c.get('objetivo'):
            print('- ficha sem perfil/objetivo: buscar perfil no Jamel (Salesforce) e objetivo nas notas de RR')
        mems = [m for m in load('memories.json') if norm(m.get('cliente', '')).startswith(chave[:18])
                and m.get('status', 'Ativa') != 'Inativa']
        print(f'\nMemórias ativas: {len(mems)}')
        for m in mems:
            txt = f'{m.get("titulo", "")} :: {m.get("descricao", "")}'
            flag = '!!' if ALERTA.search(txt) else '  '
            print(f' {flag} [{m.get("tipo", "")}] {m.get("titulo", "")}\n      {m.get("descricao", "")[:400]}')
        contrib = [x for x in load('contributions.json') if norm(x.get('cliente')) == chave]
        res = [x for x in contrib if re.search(r'resgat|saque|retirad', norm(x.get('titulo', '')))]
        apor = [x for x in contrib if x not in res][-5:]
        if res:
            print('\nResgates registrados:')
            for x in res:
                print(f'  {x.get("data")} {x.get("titulo")}')
        print('\nÚltimos aportes:')
        for x in apor:
            print(f'  {x.get("data")} {x.get("titulo")} {x.get("total") or ""}')
        acts = [a for a in load('activities.json') if norm(a.get('cliente')) == chave and a.get('status') != 'Concluído']
        if acts:
            print('\nPendências abertas:')
            for a in acts:
                print(f'  {a.get("prazo")} {a.get("nome")} :: {str(a.get("proximoPasso", ""))[:200]}')
        print()


if __name__ == '__main__':
    main()
