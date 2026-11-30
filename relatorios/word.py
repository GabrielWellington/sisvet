"""Funções de apoio para montar os relatórios em Word (.docx) do SisVet.

Todos os documentos gerados pelo sistema usam o mesmo padrão: cabeçalho com o
brasão e o nome da Prefeitura (repetido em todas as páginas), rodapé com a
identificação do relatório e a numeração das páginas, fonte Arial e tabelas
com o mesmo estilo.
"""
import io

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

FONTE = 'Arial'

# Cores do padrão visual (o azul é o mesmo dos documentos da Prefeitura)
AZUL = '002060'
CINZA_TEXTO = '595959'
CINZA_LINHA = 'BFBFBF'
CINZA_FAIXA = 'F2F2F2'
AZUL_FAIXA = 'DCE6F2'
VERDE, VERDE_FAIXA = '1E6B34', 'E2F0E6'
AMARELO, AMARELO_FAIXA = '8A6100', 'FFF2CC'
VERMELHO, VERMELHO_FAIXA = 'A61C1C', 'FBE3E1'

BRASAO = settings.BASE_DIR / 'static' / 'img' / 'brasao_promissao.png'

ORGAO = 'PREFEITURA MUNICIPAL DE PROMISSÃO'
SETOR = 'Centro de Controle de Zoonoses'

CENTRO = WD_ALIGN_PARAGRAPH.CENTER
ESQUERDA = WD_ALIGN_PARAGRAPH.LEFT
DIREITA = WD_ALIGN_PARAGRAPH.RIGHT


def _cor(hexadecimal):
    return RGBColor.from_string(hexadecimal)


# ---------------------------------------------------------------- texto

def escrever(paragrafo, texto, tamanho=10, negrito=False, italico=False, cor=None,
             espacamento=None):
    """Acrescenta um trecho de texto formatado ao parágrafo."""
    run = paragrafo.add_run(str(texto))
    run.font.name = FONTE
    run._element.rPr.rFonts.set(qn('w:eastAsia'), FONTE)
    run.font.size = Pt(tamanho)
    run.bold = negrito
    run.italic = italico
    if cor:
        run.font.color.rgb = _cor(cor)
    if espacamento:  # espaço entre letras, em pontos
        sp = OxmlElement('w:spacing')
        sp.set(qn('w:val'), str(int(espacamento * 20)))
        run._element.rPr.append(sp)
    return run


def _espacos(paragrafo, antes=0, depois=0, alinhamento=None, junto_do_proximo=False):
    formato = paragrafo.paragraph_format
    formato.space_before = Pt(antes)
    formato.space_after = Pt(depois)
    formato.line_spacing = 1.0
    if alinhamento is not None:
        paragrafo.alignment = alinhamento
    if junto_do_proximo:
        formato.keep_with_next = True
    return paragrafo


def paragrafo(doc, texto='', tamanho=10, negrito=False, italico=False, cor=None,
              alinhamento=None, antes=0, depois=4):
    p = _espacos(doc.add_paragraph(), antes, depois, alinhamento)
    if texto:
        escrever(p, texto, tamanho, negrito, italico, cor)
    return p


def titulo(doc, texto, subtitulo=None):
    """Título do documento, centralizado, logo abaixo do cabeçalho."""
    p = _espacos(doc.add_paragraph(), antes=2, depois=2, alinhamento=CENTRO)
    escrever(p, texto, 14, negrito=True, cor=AZUL)
    if subtitulo:
        p = _espacos(doc.add_paragraph(), depois=10, alinhamento=CENTRO)
        escrever(p, subtitulo, 11, cor=CINZA_TEXTO)


def secao(doc, texto):
    """Título de seção: texto azul com um fio embaixo."""
    p = _espacos(doc.add_paragraph(), antes=12, depois=5, junto_do_proximo=True)
    escrever(p, texto, 10.5, negrito=True, cor=AZUL)
    _borda_paragrafo(p, 'bottom', AZUL, espessura=6)
    return p


def _borda_paragrafo(paragrafo, lado, cor, espessura=6, distancia=2):
    p_pr = paragrafo._p.get_or_add_pPr()
    bordas = p_pr.find(qn('w:pBdr'))
    if bordas is None:
        bordas = OxmlElement('w:pBdr')
        p_pr.append(bordas)
    borda = OxmlElement(f'w:{lado}')
    borda.set(qn('w:val'), 'single')
    borda.set(qn('w:sz'), str(espessura))
    borda.set(qn('w:space'), str(distancia))
    borda.set(qn('w:color'), cor)
    bordas.append(borda)


def _campo(paragrafo, instrucao, tamanho=8, cor=CINZA_TEXTO):
    """Insere um campo do Word (PAGE, NUMPAGES) no parágrafo."""
    for tipo, texto in (('begin', None), (None, instrucao), ('end', None)):
        run = paragrafo.add_run()
        run.font.name = FONTE
        run.font.size = Pt(tamanho)
        run.font.color.rgb = _cor(cor)
        if tipo:
            marca = OxmlElement('w:fldChar')
            marca.set(qn('w:fldCharType'), tipo)
            run._element.append(marca)
        else:
            codigo = OxmlElement('w:instrText')
            codigo.set(qn('xml:space'), 'preserve')
            codigo.text = f' {texto} '
            run._element.append(codigo)


# ---------------------------------------------------------------- células e tabelas

def sombrear(celula, cor):
    tc_pr = celula._tc.get_or_add_tcPr()
    for antigo in tc_pr.findall(qn('w:shd')):
        tc_pr.remove(antigo)
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), cor)
    tc_pr.append(shd)


def texto_celula(celula, texto, tamanho=9, negrito=False, cor=None, alinhamento=CENTRO,
                 italico=False):
    celula.text = ''
    p = _espacos(celula.paragraphs[0], antes=0, depois=0, alinhamento=alinhamento)
    escrever(p, texto, tamanho, negrito, italico, cor)
    celula.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    return p


def _bordas_tabela(tabela, cor=CINZA_LINHA, espessura=4, verticais=True):
    tbl_pr = tabela._tbl.tblPr
    for antigo in tbl_pr.findall(qn('w:tblBorders')):
        tbl_pr.remove(antigo)
    bordas = OxmlElement('w:tblBorders')
    for lado in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        borda = OxmlElement(f'w:{lado}')
        some = (lado in ('left', 'right', 'insideV')) and not verticais
        borda.set(qn('w:val'), 'nil' if some else 'single')
        borda.set(qn('w:sz'), str(espessura))
        borda.set(qn('w:space'), '0')
        borda.set(qn('w:color'), cor)
        bordas.append(borda)
    tbl_pr.append(bordas)


def _margens_celulas(tabela, vertical=60, horizontal=90):
    """Folga interna das células, em vigésimos de ponto."""
    tbl_pr = tabela._tbl.tblPr
    margens = OxmlElement('w:tblCellMar')
    for lado, valor in (('top', vertical), ('left', horizontal),
                        ('bottom', vertical), ('right', horizontal)):
        item = OxmlElement(f'w:{lado}')
        item.set(qn('w:w'), str(valor))
        item.set(qn('w:type'), 'dxa')
        margens.append(item)
    tbl_pr.append(margens)


def repetir_cabecalho(linha):
    """Faz a linha se repetir no topo de cada página quando a tabela quebra."""
    tr_pr = linha._tr.get_or_add_trPr()
    marca = OxmlElement('w:tblHeader')
    marca.set(qn('w:val'), 'true')
    tr_pr.append(marca)


def nao_quebrar_linha(linha):
    tr_pr = linha._tr.get_or_add_trPr()
    marca = OxmlElement('w:cantSplit')
    marca.set(qn('w:val'), 'true')
    tr_pr.append(marca)


def larguras(tabela, valores_cm):
    """Define a largura das colunas (em centímetros).

    A largura é gravada na grade da tabela e em cada célula, porque o Word e o
    LibreOffice consultam lugares diferentes.
    """
    tabela.autofit = False
    for coluna, largura in zip(tabela.columns, valores_cm):
        coluna.width = Cm(largura)
    for linha in tabela._tbl.tr_lst:
        posicao = 0
        for tc in linha.tc_lst:
            ocupa = tc.grid_span
            tc.width = Cm(sum(valores_cm[posicao:posicao + ocupa]))
            posicao += ocupa


def nova_tabela(doc, linhas, colunas, verticais=True, folga_vertical=60):
    tabela = doc.add_table(rows=linhas, cols=colunas)
    tabela.alignment = WD_TABLE_ALIGNMENT.CENTER
    _bordas_tabela(tabela, verticais=verticais)
    _margens_celulas(tabela, vertical=folga_vertical)
    return tabela


def tabela_listagem(doc, cabecalho, linhas, larguras_cm, alinhamentos=None, tamanho=9):
    """Tabela de listagem: cabeçalho azul, linhas zebradas, sem bordas verticais."""
    alinhamentos = alinhamentos or [ESQUERDA] * len(cabecalho)
    tabela = nova_tabela(doc, 1 + len(linhas), len(cabecalho), verticais=False)
    topo = tabela.rows[0]
    repetir_cabecalho(topo)
    for celula, rotulo, alinhamento in zip(topo.cells, cabecalho, alinhamentos):
        texto_celula(celula, rotulo, tamanho, negrito=True, cor='FFFFFF', alinhamento=alinhamento)
        sombrear(celula, AZUL)
    for indice, valores in enumerate(linhas, start=1):
        linha = tabela.rows[indice]
        nao_quebrar_linha(linha)
        for celula, valor, alinhamento in zip(linha.cells, valores, alinhamentos):
            texto_celula(celula, valor, tamanho, alinhamento=alinhamento)
            if indice % 2 == 0:
                sombrear(celula, CINZA_FAIXA)
    larguras(tabela, larguras_cm)
    return tabela


def tabela_indicadores(doc, rotulos, valores, largura_total_cm=17.0):
    """Faixa de indicadores: rótulo pequeno em cima, número grande embaixo."""
    tabela = nova_tabela(doc, 2, len(rotulos))
    for i, (rotulo, valor) in enumerate(zip(rotulos, valores)):
        texto_celula(tabela.rows[0].cells[i], rotulo, 8, negrito=True, cor=AZUL)
        sombrear(tabela.rows[0].cells[i], AZUL_FAIXA)
        texto_celula(tabela.rows[1].cells[i], valor, 15, negrito=True)
    larguras(tabela, [largura_total_cm / len(rotulos)] * len(rotulos))
    return tabela


# ---------------------------------------------------------------- documento

def novo_documento(identificacao, margem_cm=2.0, paisagem=False):
    """Cria o documento com cabeçalho (brasão) e rodapé padronizados.

    ``identificacao`` é o texto que aparece no rodapé, por exemplo
    "Relatório de castrações – Novembro/2026".
    """
    doc = Document()
    estilo = doc.styles['Normal']
    estilo.font.name = FONTE
    estilo.element.rPr.rFonts.set(qn('w:eastAsia'), FONTE)
    estilo.font.size = Pt(10)

    secao_doc = doc.sections[0]
    secao_doc.page_width, secao_doc.page_height = Cm(21.0), Cm(29.7)   # A4
    if paisagem:
        secao_doc.orientation = WD_ORIENT.LANDSCAPE
        secao_doc.page_width, secao_doc.page_height = Cm(29.7), Cm(21.0)
    secao_doc.left_margin = secao_doc.right_margin = Cm(margem_cm)
    secao_doc.top_margin = Cm(3.3)        # espaço do cabeçalho com o brasão
    secao_doc.bottom_margin = Cm(1.8)
    secao_doc.header_distance = Cm(0.8)
    secao_doc.footer_distance = Cm(0.7)

    util_cm = (secao_doc.page_width - secao_doc.left_margin - secao_doc.right_margin) / 360000
    _cabecalho(secao_doc, util_cm)
    _rodape(secao_doc, identificacao, util_cm)
    return doc


def _cabecalho(secao_doc, util_cm):
    cabecalho = secao_doc.header
    cabecalho.is_linked_to_previous = False
    coluna_brasao = 2.0
    tabela = cabecalho.add_table(rows=1, cols=2, width=Cm(util_cm))
    tabela.alignment = WD_TABLE_ALIGNMENT.CENTER
    _bordas_tabela(tabela, verticais=False)
    # só o fio de baixo, na cor da Prefeitura
    bordas = tabela._tbl.tblPr.find(qn('w:tblBorders'))
    for lado in ('top', 'insideH'):
        bordas.find(qn(f'w:{lado}')).set(qn('w:val'), 'nil')
    inferior = bordas.find(qn('w:bottom'))
    inferior.set(qn('w:sz'), '12')
    inferior.set(qn('w:color'), AZUL)
    _margens_celulas(tabela, vertical=40, horizontal=60)

    esquerda, direita = tabela.rows[0].cells
    p = _espacos(esquerda.paragraphs[0], alinhamento=CENTRO)
    if BRASAO.exists():
        p.add_run().add_picture(str(BRASAO), height=Cm(1.75))
    esquerda.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p = _espacos(direita.paragraphs[0], depois=2, alinhamento=ESQUERDA)
    escrever(p, ORGAO, 13, cor=AZUL, espacamento=1.0)
    p = _espacos(direita.add_paragraph(), alinhamento=ESQUERDA)
    escrever(p, SETOR, 10, cor=CINZA_TEXTO)
    direita.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    larguras(tabela, [coluna_brasao, util_cm - coluna_brasao])

    # o parágrafo vazio que o Word cria no cabeçalho fica depois da tabela
    for vazio in cabecalho.paragraphs:
        _espacos(vazio)
        if not vazio.runs:
            vazio.paragraph_format.line_spacing = Pt(2)


def _rodape(secao_doc, identificacao, util_cm):
    rodape = secao_doc.footer
    rodape.is_linked_to_previous = False
    p = _espacos(rodape.paragraphs[0])
    _borda_paragrafo(p, 'top', CINZA_LINHA, espessura=4, distancia=4)
    # texto à esquerda e número da página à direita, na mesma linha
    p.paragraph_format.tab_stops.add_tab_stop(Cm(util_cm), alignment=2)  # 2 = direita
    emitido = timezone.localtime().strftime('%d/%m/%Y às %H:%M')
    escrever(p, f'SisVet Promissão  ·  {identificacao}  ·  Emitido em {emitido}', 8, cor=CINZA_TEXTO)
    escrever(p, '\tPágina ', 8, cor=CINZA_TEXTO)
    _campo(p, 'PAGE')
    escrever(p, ' de ', 8, cor=CINZA_TEXTO)
    _campo(p, 'NUMPAGES')


def assinatura(doc, cargo='Responsável pelo Setor de Zoonoses'):
    p = _espacos(doc.add_paragraph(), antes=36, alinhamento=CENTRO, junto_do_proximo=True)
    escrever(p, '_' * 46, 10, cor=CINZA_TEXTO)
    p = _espacos(doc.add_paragraph(), antes=2, alinhamento=CENTRO)
    escrever(p, cargo, 9)


def resposta_docx(doc, nome_arquivo):
    """Devolve o documento como download, montado em memória (nada é gravado no servidor)."""
    buffer = io.BytesIO()
    doc.save(buffer)
    resposta = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )
    resposta['Content-Disposition'] = f'attachment; filename="{nome_arquivo}"'
    return resposta
