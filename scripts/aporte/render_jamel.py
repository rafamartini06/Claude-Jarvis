"""Renderiza a 'Sugestão de aporte' no layout do PDF do Jamel (AUVP Capital)."""
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor, white

W, H = A4
VERDE = HexColor('#0B3A1C')
TXT = HexColor('#1F2328')
CINZA = HexColor('#6B7280')
CINZA_CL = HexColor('#9CA3AF')
LINHA = HexColor('#E5E7EB')
FUNDO = HexColor('#F3F4F6')
SUBLINHA = HexColor('#C7C9D9')
ML, MR = 34, W - 34


def brl(x):
    return ('R$ {:,.2f}'.format(x)).replace(',', 'X').replace('.', ',').replace('X', '.')


def usd(x):
    return ('US$ {:,.2f}'.format(x)).replace(',', 'X').replace('.', ',').replace('X', '.')


def pct(x):
    return '{:.2f}%'.format(x * 100).replace('.', ',')


def spaced(c, x, y, txt, font, size, color, right=False, gap=1.6):
    c.setFont(font, size); c.setFillColor(color)
    w = sum(c.stringWidth(ch, font, size) + gap for ch in txt) - gap
    if right:
        x -= w
    for ch in txt:
        c.drawString(x, y, ch); x += c.stringWidth(ch, font, size) + gap


def header(c, data_str):
    c.setFillColor(VERDE); c.rect(0, H - 46, W, 46, fill=1, stroke=0)
    # logo: olho + AUVP / CAPITAL
    c.setStrokeColor(white); c.setFillColor(white); c.setLineWidth(1.4)
    c.ellipse(ML, H - 28, ML + 18, H - 18, stroke=1, fill=0)
    c.circle(ML + 9, H - 23, 3.2, stroke=0, fill=1)
    c.setFont('Helvetica', 13); c.drawString(ML + 23, H - 27.5, 'AUVP')
    c.setLineWidth(.5); c.line(ML + 23, H - 30.5, ML + 37, H - 30.5)
    c.setFont('Helvetica', 3.6); c.drawString(ML + 38, H - 31.5, 'CAPITAL')
    spaced(c, MR, H - 21, 'SUGESTÃO DE APORTE', 'Helvetica', 7, white, right=True, gap=1.4)
    c.setFont('Helvetica', 5.8); c.setFillColor(white); c.drawRightString(MR, H - 30, data_str)


def footer(c, data_str, pag, tot):
    c.setStrokeColor(LINHA); c.setLineWidth(.5); c.line(ML, 30, MR, 30)
    c.setFont('Helvetica', 5.8); c.setFillColor(CINZA)
    c.drawString(ML, 20, f'AUVP Capital · Sugestão de aporte · gerado em {data_str}')
    c.drawRightString(MR, 20, f'{pag} / {tot}')


COLS = [  # (rótulo, x da borda direita/esquerda, alinhamento)
    ('ATIVO', ML + 6, 'L'), ('ATUAL', 220, 'R'), ('PREÇO', 290, 'R'), ('APÓS %', 345, 'R'),
    ('APORTE', 430, 'R'), ('QTD', MR - 6, 'R')]


def secao_altura(sec):
    return 67 + 20 * len(sec['linhas'])


def desenhar_secao(c, y, sec, aporte_total, pl_pos):
    # título
    spaced(c, ML, y, sec['titulo'], 'Helvetica-Bold', 8.2, TXT, gap=.9)
    tot = sec['aporte']
    extra = f' · {usd(sec["aporte_usd"])}' if sec.get('aporte_usd') else ''
    suf = f'{extra} · {pct(tot / aporte_total)} do aporte'
    c.setFont('Helvetica', 6.6); c.setFillColor(CINZA)
    w_suf = c.stringWidth(suf, 'Helvetica', 6.6)
    c.drawRightString(MR, y, suf)
    c.setFont('Helvetica-Bold', 6.8); c.setFillColor(TXT); c.drawRightString(MR - w_suf, y, brl(tot))
    c.setStrokeColor(SUBLINHA); c.setLineWidth(.8); c.line(ML, y - 7, MR, y - 7)
    # cabeçalho da tabela
    y -= 20
    c.setFillColor(FUNDO); c.rect(ML, y - 5, MR - ML, 15, fill=1, stroke=0)
    for lab, x, al in COLS:
        c.setFont('Helvetica', 5.6); c.setFillColor(CINZA_CL)
        (c.drawString if al == 'L' else c.drawRightString)(x, y, lab)
    c.setStrokeColor(LINHA); c.setLineWidth(.5); c.line(ML, y - 5, MR, y - 5)
    # linhas
    for ln in sec['linhas']:
        y -= 20
        c.setFont('Helvetica-Bold', 7.3); c.setFillColor(TXT); c.drawString(COLS[0][1], y, ln['ativo'])
        c.setFont('Helvetica', 7.3)
        if ln.get('atual_usd'):
            c.drawRightString(COLS[1][1], y + 3, brl(ln['atual']))
            c.setFont('Helvetica', 5.4); c.setFillColor(CINZA); c.drawRightString(COLS[1][1], y - 4, usd(ln['atual_usd']))
            c.setFont('Helvetica', 7.3); c.setFillColor(TXT)
        else:
            c.drawRightString(COLS[1][1], y, brl(ln['atual']))
        c.drawRightString(COLS[2][1], y, brl(ln['preco']) if ln.get('preco') else '—')
        c.drawRightString(COLS[3][1], y, pct(ln['apos']))
        c.setFont('Helvetica-Bold', 7.3)
        if ln.get('aporte_usd'):
            c.drawRightString(COLS[4][1], y + 3, brl(ln['aporte']))
            c.setFont('Helvetica', 5.4); c.setFillColor(CINZA); c.drawRightString(COLS[4][1] - 8, y - 4, usd(ln['aporte_usd']))
            c.setFillColor(TXT)
        else:
            c.drawRightString(COLS[4][1], y, brl(ln['aporte']))
        c.setFont('Helvetica', 7.3); c.drawRightString(COLS[5][1], y, ln['qtd'])
        c.setStrokeColor(LINHA); c.line(ML, y - 8, MR, y - 8)
    # rodapé da seção
    y -= 21
    c.setFillColor(FUNDO); c.rect(ML, y - 6, MR - ML, 17, fill=1, stroke=0)
    spaced(c, ML + 6, y, 'PATRIMÔNIO APÓS O APORTE', 'Helvetica', 6.4, CINZA, gap=.8)
    txt = brl(sec['pos'])
    if sec.get('pos_usd'):
        txt += ' · ' + usd(sec['pos_usd'])
    txt += f' · {pct(sec["pos"] / pl_pos)} da carteira'
    c.setFont('Helvetica-Bold', 6.8); c.setFillColor(TXT); c.drawRightString(MR - 6, y, txt)
    return y - 26


def gerar_pdf(path, cli, secoes):
    """cli: nome, email, conta, data (dd/mm/aaaa), pl, aporte_alocado, pl_pos"""
    # paginação
    paginas, atual, y0 = [], [], H - 226
    y = y0
    for s in secoes:
        h = secao_altura(s)
        if y - h < 40 and atual:
            paginas.append(atual); atual = []; y = H - 90
        atual.append(s); y -= h
    paginas.append(atual)
    c = canvas.Canvas(path, pagesize=A4)
    c.setTitle(f'{cli["nome"]} - {cli["conta"]} - Sugestão de aporte')
    for i, pg in enumerate(paginas, 1):
        header(c, cli['data'])
        if i == 1:
            c.setFont('Helvetica-Bold', 14.5); c.setFillColor(TXT); c.drawString(ML, H - 90, cli['nome'])
            c.setFont('Helvetica', 7.6); c.setFillColor(CINZA)
            if cli.get('email'):
                c.drawString(ML, H - 103, cli['email'])
            c.drawString(ML, H - 114, f'Conta {cli["conta"]}')
            c.setStrokeColor(LINHA); c.line(ML, H - 132, MR, H - 132)
            cw, gap = (MR - ML - 2 * 12) / 3, 12
            for k, (lab, val) in enumerate([('PL ATUAL', cli['pl']), ('APORTE ALOCADO', cli['aporte_alocado']),
                                            ('PATRIMÔNIO APÓS', cli['pl_pos'])]):
                x = ML + k * (cw + gap)
                c.setStrokeColor(LINHA); c.setFillColor(white)
                c.roundRect(x, H - 198, cw, 52, 6, stroke=1, fill=1)
                spaced(c, x + 14, H - 166, lab, 'Helvetica', 6, CINZA, gap=.8)
                c.setFont('Helvetica-Bold', 10.5); c.setFillColor(TXT); c.drawString(x + 14, H - 184, brl(val))
            y = H - 226
        else:
            y = H - 76
        for s in pg:
            y = desenhar_secao(c, y, s, cli['aporte_alocado'], cli['pl_pos'])
        footer(c, cli['data'], i, len(paginas))
        c.showPage()
    c.save()
