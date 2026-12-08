"""Monta a sugestão de aporte (basket .xlsx + PDF no layout do Jamel) a partir de um JSON.

Uso:
    python3 scripts/aporte/montar_aporte.py <entrada.json>

Entrada (valores lidos do Jamel via API: get_aportes_carteira view=ativos, pool, portfolio):
{
  "nome": "TIAGO JOSE DOS SANTOS", "conta": "005736924", "email": "...", "data": "2026-12-02",
  "aporte": 30000, "pl": 1349079.50,
  "metas": {"AN": .25, "FII": .10, "CR": .01, "RF": .50, "RFI": .14},
  "rf_atual": 856051.0,
  "an":  [["BBDC4", 10505.04, 15.54, 9], ...],     # ticker, posição R$, preço carteira, nota diagrama
  "fii": [["XPML11", 7918.24, 89.98, 6], ...],
  "ai_basket": false,   # opcional: true se a classe AI for ETF de bolsa (ex.: IVVB11) e deve entrar na basket Home Broker
  "ai":  [["SPHQ", 4907.52, 463.5, 6], ...],      # opcional: ações internacionais (ETFs), preço já em R$; fora da basket Home Broker
  "cr":  ["XBT BITCOIN (XBT)", 4903.01, 336923.25],            # opcional
  "cr_total": 9361.89,                                          # opcional: total da classe CR (inclui cripto congelada)
  "rfi": {"brl": 130848.45, "usd": 23500.08},                  # opcional (money market USD)
  "rf_exibir": 546385,    # opcional: RF atual a mostrar no PDF quando rf_atual for ajustado só para o cálculo
  "rf": {"atual": {"Prefixado": 0, "IPCA+": 0, "Pós-fixado (CDI)": 0}, "aporte": {"Prefixado": 0, "IPCA+": 0, "Pós-fixado (CDI)": 0}}  # valores em múltiplos de 1000,  # opcional: RF por categoria
  "extra": [{"titulo": "AÇÕES INTERNACIONAIS", "ativo": "ETF (a definir)", "atual": 0, "valor": 0}],  # opcional
  "rf_sem_aporte": false,  # true só se a RF deve ficar de fora de propósito (sem isso, RF alvo >= R$ 1.000 exige a chave "rf")
  "pl_exibir": 0,  # opcional: PL real a mostrar no cabeçalho quando "pl" foi ajustado para encaixar um valor fixo via "extra"
  "aceita_sobra": false,  # true se a sobra (aporte - alocado) acima de 6% for intencional
  "intl_minimo": 10000,   # opcional (padrão 10000): internacional (AI + RFI) abaixo disso vai para as demais classes
  "excluir": ["POMO4"],                                        # opcional: não comprar
  "saldo_conta": 2220.24, "liquidez_d0": 346959.87, "liquidez_minima": 0,
  "saida": "/pasta/de/saida/"
}
Fluxo: meta do cliente no Jamel (metas_jamel: true) > valor do aporte > distribuição só nas classes que ele já possui; ativo/classe novo só depois de cadastrado no Jamel.
Regra de universo: SÓ ativos que o cliente já tem na carteira (diagrama do Jamel); o script recusa ativo sem posição.
Regra: aporte entre classes proporcional à falta para a meta (meta x PL pós-aporte - atual);
em AN/FII alvo por ativo proporcional à nota do diagrama, compra proporcional à falta do ativo,
quantidade inteira ao preço da carteira. Validado contra o export do Jamel em 02/12/2026
(Tiago José): mesmos 15 ativos, FIIs idênticos; ações com diferença de 1 a 11 papéis.
"""
import datetime, json, math, os, sys
import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_jamel import gerar_pdf  # noqa: E402


def distribuir(ativos, valor, excluir):
    ativos = [a for a in ativos]
    total_pos = sum(a[1] for a in ativos) + valor
    elegiveis = [a for a in ativos if a[3] > 0 and a[0] not in excluir]
    sn = sum(a[3] for a in elegiveis)
    defic = {a[0]: max(0.0, total_pos * a[3] / sn - a[1]) for a in elegiveis}
    sd = sum(defic.values())
    out = []
    for t, v, p, n in elegiveis:
        q = math.floor(valor * defic[t] / sd / p) if sd else 0
        if q > 0:
            out.append(dict(ticker=t, atual=v, preco=p, qtd=q, valor=round(q * p, 2)))
    return out


def main(cfg):
    # Trava (08/12/2026): o universo de ativos é SOMENTE o que o cliente já tem na carteira (diagrama no Jamel).
    # O pool geral nunca entra. Ativo novo só se o Rafael o adicionar à carteira do cliente no Jamel (ele passa a ter posição).
    novos = [f"{a[0]}" for k in ('an', 'fii', 'ai') for a in cfg.get(k, []) if a[1] <= 0 and a[0] not in set(cfg.get('excluir', []))]
    if novos:
        raise SystemExit('ERRO: ativos sem posição na carteira do cliente (pool geral não é permitido): ' + ', '.join(novos) +
                         '. Use só os ativos que o cliente já tem; ativo novo o Rafael adiciona no Jamel.')
    pl, aporte, metas = cfg['pl'], cfg['aporte'], cfg['metas']
    if not cfg.get('metas_jamel'):
        raise SystemExit('ERRO: "metas" deve ser a meta do cliente no Jamel (get_aportes_catalogo view=metas). '
                         'Confirme com "metas_jamel": true na entrada.')
    excluir = set(cfg.get('excluir', []))
    data = datetime.date.fromisoformat(cfg['data'])
    cr, rfi = cfg.get('cr'), cfg.get('rfi')
    atual = {'AN': sum(a[1] for a in cfg['an']), 'FII': sum(a[1] for a in cfg['fii']),
             'CR': cfg.get('cr_total', cr[1] if cr else 0.0), 'RF': cfg['rf_atual'], 'RFI': rfi['brl'] if rfi else 0.0}
    if cfg.get('ai'):
        atual['AI'] = sum(x[1] for x in cfg['ai'])
    pl_pos = pl + aporte
    falta = {k: max(0.0, metas.get(k, 0) * pl_pos - atual[k]) for k in atual}
    if not cr:
        falta['CR'] = 0.0
    if not rfi:
        falta['RFI'] = 0.0
    # Só distribui nas classes que o cliente JÁ possui em carteira (regra do Rafael, 08/12/2026).
    sem_classe = [k for k in falta if atual[k] <= 0 and falta[k] > 0]
    if sem_classe:
        print('Classes sem posição na carteira (não recebem aporte; cadastrar ativo no Jamel antes): ' + ', '.join(sem_classe))
        for k in sem_classe:
            falta[k] = 0.0
    alvo = {k: aporte * falta[k] / sum(falta.values()) for k in falta}
    intl = alvo.get('AI', 0.0) + alvo.get('RFI', 0.0)
    intl_min = cfg.get('intl_minimo', 10000.0)
    if 0 < intl < intl_min:  # internacional abaixo do mínimo: redistribui nas demais classes
        print(f'Internacional (ações + RF) = R$ {intl:,.2f} < R$ {intl_min:,.0f}: redistribuído nas demais classes')
        falta['AI'] = falta['RFI'] = 0.0
        alvo = {k: aporte * falta[k] / sum(falta.values()) for k in falta}

    ord_an = distribuir(cfg['an'], alvo['AN'], excluir)
    ord_fii = distribuir(cfg['fii'], alvo['FII'], excluir)
    ord_ai = distribuir(cfg['ai'], alvo['AI'], excluir) if cfg.get('ai') else []
    ap_cr, ap_rfi = round(alvo['CR'], 2), round(alvo['RFI'], 2)
    rf_cfg = cfg.get('rf')            # {"atual": {"Prefixado": v, ...}, "aporte": {"Prefixado": v, ...}}
    extras = cfg.get('extra', [])     # [{"titulo","ativo","atual","valor"}] (ex.: ETFs internacionais a definir)
    if rf_cfg:  # renda fixa só aceita aplicação em múltiplos de R$ 1.000
        for cat, v in rf_cfg['aporte'].items():
            if v % 1000:
                raise SystemExit(f'RF {cat}: R$ {v:,.2f} não é múltiplo de R$ 1.000 (renda fixa aporta em valores cheios)')
    ap_rf = sum(rf_cfg['aporte'].values()) if rf_cfg else 0.0
    ap_extra = sum(e['valor'] for e in extras)
    alocado = sum(o['valor'] for o in ord_an + ord_fii + ord_ai) + ap_cr + ap_rfi + ap_rf + ap_extra

    # Travas anti-PDF incompleto (07/12/2026: o PDF do Renato saiu com R$ 16,5 mil de R$ 25 mil porque a RF não foi informada).
    if alvo['RF'] >= 1000 and not rf_cfg and not cfg.get('rf_sem_aporte'):
        raise SystemExit(
            f'RF Brasil tem R$ {alvo["RF"]:,.2f} para alocar e o PDF não mostra renda fixa sem a chave "rf". '
            'Informe "rf": {"atual": {categoria: valor}, "aporte": {categoria: múltiplo de 1000}} '
            '(ou "rf_sem_aporte": true se a RF deve ficar de fora de propósito).')
    if rf_cfg and abs(ap_rf - alvo['RF']) > 1000:
        print(f'ATENÇÃO: RF informada R$ {ap_rf:,.2f} difere da alvo R$ {alvo["RF"]:,.2f} em mais de R$ 1.000.')
    sobra = aporte - alocado
    if sobra > max(1500.0, 0.06 * aporte) and not cfg.get('aceita_sobra'):
        raise SystemExit(
            f'PDF cobriria só R$ {alocado:,.2f} de R$ {aporte:,.2f} (sobra R$ {sobra:,.2f}). '
            'Revise as classes (rf/extra) ou use "aceita_sobra": true se a sobra for intencional.')

    base = f"{cfg['nome']} - {cfg['conta']} - {data:%d-%m-%Y}"
    out = cfg.get('saida', './')
    os.makedirs(out, exist_ok=True)

    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Ordens'
    ws.append(['NUMERO_CONTA', 'VALIDADE_PUSH', 'VALIDADE_ORDEM', 'ATIVO', 'ESTRATEGIA', 'DIRECAO', 'QUANTIDADE', 'TIPO_PRECO'])
    for o in ord_an + ord_fii + (ord_ai if cfg.get('ai_basket') else []):
        ws.append([cfg['conta'], 'hoje', 'hoje', o['ticker'], 'position', 'compra', int(o['qtd']), 'mercado'])
    wb.save(os.path.join(out, base + '_basket.xlsx'))

    def sec_rv(titulo, ords, atual_cls):
        ords = sorted(ords, key=lambda o: -o['valor'])
        ap = sum(o['valor'] for o in ords)
        return dict(titulo=titulo, aporte=ap, pos=atual_cls + ap,
                    linhas=[dict(ativo=o['ticker'], atual=o['atual'], preco=o['preco'],
                                 apos=(o['atual'] + o['valor']) / pl_pos, aporte=o['valor'], qtd=str(o['qtd']))
                            for o in ords])

    secoes = []
    if ord_an:
        secoes.append(sec_rv('AÇÕES NACIONAIS', ord_an, atual['AN']))
    if ord_fii:
        secoes.append(sec_rv('FUNDOS IMOBILIÁRIOS', ord_fii, atual['FII']))
    if ord_ai:
        secoes.append(sec_rv('AÇÕES INTERNACIONAIS', ord_ai, atual['AI']))
    if cr and ap_cr > 0:
        secoes.append(dict(titulo='CRIPTOMOEDAS', aporte=ap_cr, pos=cr[1] + ap_cr,
                           linhas=[dict(ativo=cr[0], atual=cr[1], preco=cr[2], apos=(cr[1] + ap_cr) / pl_pos,
                                        aporte=ap_cr, qtd=('{:.4f}'.format(ap_cr / cr[2]) if cr[2] else 'cotação do dia'))]))
    if rfi and ap_rfi > 0:
        fx = rfi['brl'] / rfi['usd']
        secoes.append(dict(titulo='RENDA FIXA INTERNACIONAL', aporte=ap_rfi, aporte_usd=ap_rfi / fx,
                           pos=rfi['brl'] + ap_rfi, pos_usd=rfi['usd'] + ap_rfi / fx,
                           linhas=[dict(ativo='MONEY MARKET', atual=rfi['brl'], atual_usd=rfi['usd'], preco=None,
                                        apos=(rfi['brl'] + ap_rfi) / pl_pos, aporte=ap_rfi,
                                        aporte_usd=ap_rfi / fx, qtd='1')]))
    if rf_cfg:
        linhas = []
        for cat, v in rf_cfg['aporte'].items():
            if v <= 0:  # o PDF mostra só o que será aplicado (pedido do Rafael, 07/12/2026)
                continue
            at = rf_cfg['atual'].get(cat, 0.0)
            linhas.append(dict(ativo=cat.upper(), atual=at, preco=None,
                               apos=(at + v) / pl_pos, aporte=v, qtd='—'))
        secoes.append(dict(titulo='RENDA FIXA BRASIL POR CATEGORIA', aporte=ap_rf, pos=cfg.get('rf_exibir', cfg['rf_atual']) + ap_rf, linhas=linhas))
    for e in extras:
        secoes.append(dict(titulo=e['titulo'], aporte=e['valor'], pos=e.get('atual', 0.0) + e['valor'],
                           linhas=[dict(ativo=e['ativo'], atual=e.get('atual', 0.0), preco=None,
                                        apos=(e.get('atual', 0.0) + e['valor']) / pl_pos, aporte=e['valor'], qtd='—')]))
    gerar_pdf(os.path.join(out, base + '.pdf'),
              dict(nome=cfg['nome'], email=cfg.get('email', ''), conta=cfg['conta'], data=f'{data:%d/%m/%Y}',
                   pl=cfg.get('pl_exibir', pl), aporte_alocado=alocado, pl_pos=pl_pos), secoes)

    # funding x liquidez mínima
    saldo = cfg.get('saldo_conta', 0.0)
    resgatar = max(0.0, alocado - saldo)
    livre = cfg.get('liquidez_d0', 0.0) - cfg.get('liquidez_minima', 0.0) - saldo
    print(f'CONFERÊNCIA: PDF/basket cobrem R$ {alocado:,.2f} de R$ {aporte:,.2f} (sobra R$ {aporte - alocado:,.2f}).')
    print(f'Alocado {alocado:,.2f} | AN {alvo["AN"]:,.2f} FII {alvo["FII"]:,.2f} CR {ap_cr:,.2f} RFI {ap_rfi:,.2f} | RF Brasil (produto a definir) {alvo["RF"]:,.2f}')
    print('Classes atual %:', {k: round(v / pl * 100, 1) for k, v in atual.items()}, '| metas:', metas)
    print(f'Saldo em conta {saldo:,.2f} | resgate necessário {resgatar:,.2f} | liquidez livre acima do mínimo {livre:,.2f}')
    if cfg.get('liquidez_d0') and resgatar > livre:
        print('ATENÇÃO: o resgate fura a liquidez mínima do cliente. Reduzir o aporte ou pedir TED.')
    for o in ord_an + ord_fii:
        print(f"  {o['ticker']:8} {o['qtd']:>6}  {o['valor']:>10,.2f}")


if __name__ == '__main__':
    with open(sys.argv[1], encoding='utf-8') as f:
        main(json.load(f))
