from django.shortcuts import render
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import admin
from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from datetime import timedelta, date
from collections import OrderedDict

from atendimentos.models import Atendimento, Doenca
from castracoes.models import Castracao
from cadastros.models import Animal, Tutor, ObitoAnimal
from vacinacoes.models import BoletimVacinacaoRaiva
from visitas.models import Visita

from . import word


@login_required
def dashboard(request):
    hoje = timezone.now().date()
    proximos_7_dias = hoje + timedelta(days=7)

    # --- Período selecionado (mês/ano de referência para os cartões e status) ---
    try:
        ano_ref = int(request.GET.get('ano', hoje.year))
        mes_ref = int(request.GET.get('mes', hoje.month))
        inicio_mes = date(ano_ref, mes_ref, 1)
    except (ValueError, TypeError):
        ano_ref, mes_ref = hoje.year, hoje.month
        inicio_mes = hoje.replace(day=1)

    if mes_ref == 12:
        fim_mes = date(ano_ref + 1, 1, 1) - timedelta(days=1)
    else:
        fim_mes = date(ano_ref, mes_ref + 1, 1) - timedelta(days=1)

    # --- Quantidade de meses no gráfico de histórico ---
    try:
        qtd_meses_historico = int(request.GET.get('meses', 6))
        if qtd_meses_historico not in (3, 6, 12):
            qtd_meses_historico = 6
    except (ValueError, TypeError):
        qtd_meses_historico = 6

    inicio_historico = (inicio_mes - timedelta(days=30 * qtd_meses_historico)).replace(day=1)

    atendimentos_hoje = Atendimento.objects.filter(data_atendimento__date=hoje).count()
    atendimentos_mes = Atendimento.objects.filter(
        data_atendimento__date__gte=inicio_mes, data_atendimento__date__lte=fim_mes
    ).count()
    castracoes_hoje = Castracao.objects.filter(data_agendada=hoje).count()
    castracoes_realizadas_mes = Castracao.objects.filter(
        data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='REALIZADA'
    ).count()
    animais_ativos = Animal.objects.filter(status='ATIVO').count()
    tutores_total = Tutor.objects.count()
    obitos_mes = ObitoAnimal.objects.filter(data_obito__gte=inicio_mes, data_obito__lte=fim_mes).count()
    visitas_mes = Visita.objects.filter(data_visita__gte=inicio_mes, data_visita__lte=fim_mes).count()

    boletins_mes = BoletimVacinacaoRaiva.objects.filter(data__gte=inicio_mes, data__lte=fim_mes)
    vacinacoes_mes = sum(b.total for b in boletins_mes)

    atendimentos_por_mes = OrderedDict()
    mes_atual = inicio_historico
    while mes_atual <= inicio_mes:
        chave = mes_atual.strftime('%m/%Y')
        atendimentos_por_mes[chave] = 0
        if mes_atual.month == 12:
            mes_atual = mes_atual.replace(year=mes_atual.year + 1, month=1)
        else:
            mes_atual = mes_atual.replace(month=mes_atual.month + 1)

    atendimentos_qs = Atendimento.objects.filter(data_atendimento__gte=inicio_historico)
    for at in atendimentos_qs:
        chave = at.data_atendimento.strftime('%m/%Y')
        if chave in atendimentos_por_mes:
            atendimentos_por_mes[chave] += 1

    castracoes_status = {
        'Agendada': Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='AGENDADA').count(),
        'Compareceu': Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='COMPARECEU').count(),
        'Faltou': Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='FALTOU').count(),
        'Realizada': Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='REALIZADA').count(),
        'Cancelada': Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='CANCELADA').count(),
    }

    animais_especies = {
        'Cão': Animal.objects.filter(status='ATIVO', especie='CAO').count(),
        'Gato': Animal.objects.filter(status='ATIVO', especie='GATO').count(),
        'Outro': Animal.objects.filter(status='ATIVO', especie='OUTRO').count(),
    }

    doencas_ranking = (
        Atendimento.objects.filter(doenca_confirmada__isnull=False)
        .values('doenca_confirmada__nome')
        .annotate(total=Count('id'))
        .order_by('-total')[:5]
    )

    vacinacoes_tipos = {
        'Rotina': sum(b.total for b in BoletimVacinacaoRaiva.objects.filter(tipo_vacinacao='ROTINA')),
        'Campanha': sum(b.total for b in BoletimVacinacaoRaiva.objects.filter(tipo_vacinacao='CAMPANHA')),
        'Cobertura de foco': sum(b.total for b in BoletimVacinacaoRaiva.objects.filter(tipo_vacinacao='COBERTURA_FOCO')),
    }

    proximas_castracoes = Castracao.objects.filter(
        data_agendada__gte=hoje,
        data_agendada__lte=proximos_7_dias,
        status='AGENDADA'
    ).select_related('animal', 'tutor').order_by('data_agendada', 'periodo')[:10]

    ultimos_atendimentos = Atendimento.objects.select_related(
        'animal', 'veterinaria', 'doenca_confirmada'
    ).order_by('-data_atendimento')[:5]

    # --- Todas as faltas do mês selecionado (sem limite de 10) ---
    faltas_do_mes = Castracao.objects.filter(
        data_agendada__gte=inicio_mes, data_agendada__lte=fim_mes, status='FALTOU'
    ).select_related('animal', 'tutor').order_by('data_agendada', 'periodo')

    meses_nomes = [
        (1, 'Janeiro'), (2, 'Fevereiro'), (3, 'Março'), (4, 'Abril'),
        (5, 'Maio'), (6, 'Junho'), (7, 'Julho'), (8, 'Agosto'),
        (9, 'Setembro'), (10, 'Outubro'), (11, 'Novembro'), (12, 'Dezembro'),
    ]
    mes_nome_selecionado = dict(meses_nomes).get(mes_ref, '')

    contexto = {
        'atendimentos_mes': atendimentos_mes,
        'castracoes_hoje': castracoes_hoje,
        'castracoes_realizadas_mes': castracoes_realizadas_mes,
        'animais_ativos': animais_ativos,
        'tutores_total': tutores_total,
        'obitos_mes': obitos_mes,
        'vacinacoes_mes': vacinacoes_mes,
        'visitas_mes': visitas_mes,
        'atendimentos_por_mes_labels': list(atendimentos_por_mes.keys()),
        'atendimentos_por_mes_valores': list(atendimentos_por_mes.values()),
        'castracoes_status_labels': list(castracoes_status.keys()),
        'castracoes_status_valores': list(castracoes_status.values()),
        'animais_especies_labels': list(animais_especies.keys()),
        'animais_especies_valores': list(animais_especies.values()),
        'doencas_ranking_labels': [d['doenca_confirmada__nome'] for d in doencas_ranking],
        'doencas_ranking_valores': [d['total'] for d in doencas_ranking],
        'vacinacoes_tipos_labels': list(vacinacoes_tipos.keys()),
        'vacinacoes_tipos_valores': list(vacinacoes_tipos.values()),
        'proximas_castracoes': proximas_castracoes,
        'ultimos_atendimentos': ultimos_atendimentos,
        'faltas_do_mes': faltas_do_mes,
        'total_faltas_do_mes': faltas_do_mes.count(),
        'ano_atual': hoje.year,
        'anos_disponiveis': list(range(hoje.year, hoje.year - 5, -1)),
        # período selecionado, para o formulário de filtro
        'mes_selecionado': mes_ref,
        'ano_selecionado': ano_ref,
        'meses_historico_selecionado': qtd_meses_historico,
        'meses_nomes': meses_nomes,
        'mes_nome_selecionado': mes_nome_selecionado,
    }

    return render(request, 'relatorios/dashboard.html', contexto)


@login_required
def relatorio_geral(request):
    return render(request, 'relatorios/relatorio_geral.html', {})


# Critério único usado em todos os relatórios para contar uma castração como
# efetivada: o procedimento registrado como Realizada ou o animal que Compareceu.
STATUS_CASTRACAO_EFETIVADA = ('REALIZADA', 'COMPARECEU')

ANO_MINIMO = 2000


def _ano_valido(valor, padrao):
    """Converte o ano recebido pela URL; anos inválidos voltam ao padrão."""
    try:
        ano = int(valor)
    except (TypeError, ValueError):
        return padrao
    if ANO_MINIMO <= ano <= timezone.now().year + 1:
        return ano
    return padrao


def _ler_mes_ano(request):
    """Lê ?mes= e ?ano= da requisição, usando o mês atual quando inválidos."""
    hoje = timezone.now().date()
    try:
        mes = int(request.GET.get('mes', hoje.month))
        if not 1 <= mes <= 12:
            raise ValueError
    except (TypeError, ValueError):
        mes = hoje.month
    ano = _ano_valido(request.GET.get('ano', hoje.year), hoje.year)
    return mes, ano


MESES_NOMES = [
    '', 'Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
    'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'
]


def _coleta_dados_castracoes(mes_selecionado, ano_selecionado):
    """Reúne todos os dados do relatório de castrações de um mês/ano.
    Usado tanto pela tela (detalhes_castracoes) quanto pela exportação em .docx,
    para garantir que os dois mostrem exatamente os mesmos números.
    """
    hoje = timezone.now().date()

    inicio_mes = date(ano_selecionado, mes_selecionado, 1)
    if mes_selecionado == 12:
        fim_mes = date(ano_selecionado + 1, 1, 1)
    else:
        fim_mes = date(ano_selecionado, mes_selecionado + 1, 1)

    seis_meses_atras = (inicio_mes - timedelta(days=180)).replace(day=1)

    anos_disponiveis = list(range(hoje.year, hoje.year - 5, -1))

    castracoes_mes = Castracao.objects.filter(data_agendada__gte=inicio_mes, data_agendada__lt=fim_mes)
    total_mes = castracoes_mes.count()
    agendadas_mes = castracoes_mes.filter(status='AGENDADA').count()
    compareceram_mes = castracoes_mes.filter(status='COMPARECEU').count()
    faltaram_mes = castracoes_mes.filter(status='FALTOU').count()
    realizadas_mes = castracoes_mes.filter(status='REALIZADA').count()
    canceladas_mes = castracoes_mes.filter(status='CANCELADA').count()

    com_resultado = compareceram_mes + faltaram_mes + realizadas_mes
    if com_resultado > 0:
        taxa_comparecimento = round(
            ((compareceram_mes + realizadas_mes) / com_resultado) * 100, 1
        )
    else:
        taxa_comparecimento = 0

    castracoes_realizadas = castracoes_mes.filter(status__in=STATUS_CASTRACAO_EFETIVADA).select_related('animal')
    cao_macho = castracoes_realizadas.filter(animal__especie='CAO', animal__sexo='MACHO').count()
    cao_femea = castracoes_realizadas.filter(animal__especie='CAO', animal__sexo='FEMEA').count()
    gato_macho = castracoes_realizadas.filter(animal__especie='GATO', animal__sexo='MACHO').count()
    gato_femea = castracoes_realizadas.filter(animal__especie='GATO', animal__sexo='FEMEA').count()

    manha_mes = castracoes_realizadas.filter(periodo='MANHA').count()
    tarde_mes = castracoes_realizadas.filter(periodo='TARDE').count()

    historico = OrderedDict()
    mes_atual = seis_meses_atras
    while mes_atual <= hoje:
        chave = mes_atual.strftime('%m/%Y')
        historico[chave] = {'realizadas': 0, 'faltas': 0}
        if mes_atual.month == 12:
            mes_atual = mes_atual.replace(year=mes_atual.year + 1, month=1)
        else:
            mes_atual = mes_atual.replace(month=mes_atual.month + 1)

    castracoes_periodo = Castracao.objects.filter(data_agendada__gte=seis_meses_atras)
    for c in castracoes_periodo:
        chave = c.data_agendada.strftime('%m/%Y')
        if chave in historico:
            if c.status in STATUS_CASTRACAO_EFETIVADA:
                historico[chave]['realizadas'] += 1
            elif c.status == 'FALTOU':
                historico[chave]['faltas'] += 1

    faltas_do_mes = Castracao.objects.filter(
        data_agendada__gte=inicio_mes, data_agendada__lt=fim_mes, status='FALTOU'
    ).select_related('animal', 'tutor').order_by('data_agendada', 'periodo')

    proximas = Castracao.objects.filter(
        data_agendada__gte=hoje,
        status='AGENDADA'
    ).select_related('animal', 'tutor').order_by('data_agendada', 'periodo')[:15]

    meses_nomes_pt = {
        1: 'Janeiro', 2: 'Fevereiro', 3: 'Março', 4: 'Abril', 5: 'Maio', 6: 'Junho',
        7: 'Julho', 8: 'Agosto', 9: 'Setembro', 10: 'Outubro', 11: 'Novembro', 12: 'Dezembro',
    }

    contexto = {
        'total_mes': total_mes,
        'agendadas_mes': agendadas_mes,
        'compareceram_mes': compareceram_mes,
        'faltaram_mes': faltaram_mes,
        'realizadas_mes': realizadas_mes,
        'canceladas_mes': canceladas_mes,
        'taxa_comparecimento': taxa_comparecimento,
        'cao_macho': cao_macho,
        'cao_femea': cao_femea,
        'gato_macho': gato_macho,
        'gato_femea': gato_femea,
        'manha_mes': manha_mes,
        'tarde_mes': tarde_mes,
        'historico_labels': list(historico.keys()),
        'historico_realizadas': [h['realizadas'] for h in historico.values()],
        'historico_faltas': [h['faltas'] for h in historico.values()],
        'faltas_do_mes': faltas_do_mes,
        'total_faltas_do_mes': faltas_do_mes.count(),
        'proximas': proximas,
        'mes_selecionado': mes_selecionado,
        'ano_selecionado': ano_selecionado,
        'mes_nome_selecionado': meses_nomes_pt.get(mes_selecionado, ''),
        'anos_disponiveis': anos_disponiveis,
        'meses_nomes': sorted(meses_nomes_pt.items()),
    }

    return contexto



# Quem pode abrir os relatórios: usuários com permissão de consultar castrações
# (os dois grupos do SisVet a têm). Sem sessão, o usuário vai para o login; com
# sessão e sem a permissão, recebe "acesso negado" (403).
PERMISSAO_RELATORIOS = 'castracoes.view_castracao'


@login_required
@permission_required(PERMISSAO_RELATORIOS, raise_exception=True)
def detalhes_castracoes(request):
    # Mês/ano escolhido pelo usuário via ?mes=8&ano=2026, com o mês atual como padrão
    mes_selecionado, ano_selecionado = _ler_mes_ano(request)

    contexto = {**admin.site.each_context(request),
                **_coleta_dados_castracoes(mes_selecionado, ano_selecionado)}
    return render(request, 'relatorios/detalhes_castracoes.html', contexto)


def _nome_do_animal(castracao):
    return castracao.animal.nome or '(sem nome)'


@login_required
@permission_required(PERMISSAO_RELATORIOS, raise_exception=True)
def exportar_castracoes_docx(request):
    """Gera o relatório de castrações do mês/ano filtrado em .docx,
    espelhando os números mostrados na tela de Detalhes de castrações.
    """
    mes_selecionado, ano_selecionado = _ler_mes_ano(request)

    d = _coleta_dados_castracoes(mes_selecionado, ano_selecionado)
    mes_nome = d['mes_nome_selecionado']

    doc = word.novo_documento(f'Relatório de castrações – {mes_nome}/{ano_selecionado}')
    word.titulo(doc, 'RELATÓRIO DE CASTRAÇÕES', f'{mes_nome} de {ano_selecionado}')

    # --- Resumo do mês (mesmos contadores da tela) ---
    word.secao(doc, 'Resumo do mês')
    word.tabela_indicadores(
        doc,
        ['Total no mês', 'Agendadas', 'Realizadas', 'Compareceram', 'Faltaram', 'Canceladas'],
        [d['total_mes'], d['agendadas_mes'], d['realizadas_mes'],
         d['compareceram_mes'], d['faltaram_mes'], d['canceladas_mes']],
    )

    # --- Taxa de comparecimento em destaque ---
    efetivadas = d['compareceram_mes'] + d['realizadas_mes']
    com_resultado = efetivadas + d['faltaram_mes']
    taxa = d['taxa_comparecimento']
    if not com_resultado:
        cor, faixa, valor = word.CINZA_TEXTO, word.CINZA_FAIXA, '—'
        detalhe = 'Ainda não há registros com resultado neste mês.'
    else:
        if taxa >= 80:
            cor, faixa = word.VERDE, word.VERDE_FAIXA
        elif taxa >= 50:
            cor, faixa = word.AMARELO, word.AMARELO_FAIXA
        else:
            cor, faixa = word.VERMELHO, word.VERMELHO_FAIXA
        valor = f'{taxa}%'.replace('.', ',')
        detalhe = f'{efetivadas} compareceram de {com_resultado} registros com resultado'

    word.paragrafo(doc, depois=2)
    destaque = word.nova_tabela(doc, 1, 2, verticais=False, folga_vertical=110)
    esquerda, direita = destaque.rows[0].cells
    p = word.texto_celula(esquerda, 'Taxa de comparecimento no mês', 10.5, negrito=True,
                          cor=cor, alinhamento=word.ESQUERDA)
    p = esquerda.add_paragraph()
    p.paragraph_format.space_before = p.paragraph_format.space_after = 0
    word.escrever(p, detalhe, 8.5, cor=word.CINZA_TEXTO)
    word.texto_celula(direita, valor, 20, negrito=True, cor=cor, alinhamento=word.DIREITA)
    for celula in (esquerda, direita):
        word.sombrear(celula, faixa)
    word.larguras(destaque, [12.5, 4.5])

    # --- Castrações efetivadas por espécie e sexo ---
    word.secao(doc, 'Castrações efetivadas por espécie e sexo')
    caes = (d['cao_macho'], d['cao_femea'])
    gatos = (d['gato_macho'], d['gato_femea'])
    linhas = [
        ('Cães', caes[0], caes[1], sum(caes)),
        ('Gatos', gatos[0], gatos[1], sum(gatos)),
        ('Total', caes[0] + gatos[0], caes[1] + gatos[1], sum(caes) + sum(gatos)),
    ]
    tabela = word.nova_tabela(doc, 4, 4)
    for celula, rotulo in zip(tabela.rows[0].cells, ['Espécie', 'Machos', 'Fêmeas', 'Total']):
        word.texto_celula(celula, rotulo, 9, negrito=True, cor='FFFFFF')
        word.sombrear(celula, word.AZUL)
    for linha, valores in zip(tabela.rows[1:], linhas):
        total = valores[0] == 'Total'
        for indice, (celula, valor) in enumerate(zip(linha.cells, valores)):
            word.texto_celula(celula, valor, 10 if indice else 9.5,
                              negrito=total or indice in (0, 3),
                              alinhamento=word.ESQUERDA if indice == 0 else word.CENTRO)
            if total:
                word.sombrear(celula, word.AZUL_FAIXA)
    word.larguras(tabela, [5.0, 4.0, 4.0, 4.0])
    word.paragrafo(
        doc,
        f'São contadas as castrações com o status Compareceu ou Realizada.  '
        f'Por período: {d["manha_mes"]} pela manhã e {d["tarde_mes"]} à tarde.',
        8.5, italico=True, cor=word.CINZA_TEXTO, antes=4)

    # --- Faltas do mês ---
    faltas = list(d['faltas_do_mes'])
    word.secao(doc, f'Faltas em {mes_nome.lower()} de {ano_selecionado} ({d["total_faltas_do_mes"]})')
    if faltas:
        word.tabela_listagem(
            doc,
            ['Data', 'Período', 'Animal', 'Tutor', 'Telefone'],
            [(c.data_agendada.strftime('%d/%m/%Y'), c.get_periodo_display(),
              _nome_do_animal(c), c.tutor.nome, c.tutor.telefone or '—') for c in faltas],
            [2.3, 1.9, 4.0, 5.8, 3.0],
        )
    else:
        word.paragrafo(doc, f'Nenhuma falta registrada em {mes_nome.lower()} de {ano_selecionado}.',
                       9, italico=True, cor=word.CINZA_TEXTO)

    # --- Próximas castrações agendadas ---
    proximas = list(d['proximas'])
    word.secao(doc, 'Próximas castrações agendadas')
    if proximas:
        word.tabela_listagem(
            doc,
            ['Data', 'Período', 'Animal', 'Tutor'],
            [(c.data_agendada.strftime('%d/%m/%Y'), c.get_periodo_display(),
              _nome_do_animal(c), c.tutor.nome) for c in proximas],
            [2.3, 1.9, 5.0, 7.8],
        )
    else:
        word.paragrafo(doc, 'Nenhuma castração agendada.', 9, italico=True, cor=word.CINZA_TEXTO)

    word.assinatura(doc)

    nome_arquivo = f'relatorio_castracoes_{mes_selecionado:02d}_{ano_selecionado}.docx'
    return word.resposta_docx(doc, nome_arquivo)


MESES_PT = [
    'JANEIRO', 'FEVEREIRO', 'MARÇO', 'ABRIL',
    'MAIO', 'JUNHO', 'JULHO', 'AGOSTO',
    'SETEMBRO', 'OUTUBRO', 'NOVEMBRO', 'DEZEMBRO',
]


def _coleta_dados_mes(ano, mes):
    primeiro_dia = date(ano, mes, 1)
    if mes == 12:
        ultimo_dia = date(ano + 1, 1, 1) - timedelta(days=1)
    else:
        ultimo_dia = date(ano, mes + 1, 1) - timedelta(days=1)

    visitas_urbana = Visita.objects.filter(
        data_visita__gte=primeiro_dia, data_visita__lte=ultimo_dia, area='URBANA'
    ).count()
    visitas_rural = Visita.objects.filter(
        data_visita__gte=primeiro_dia, data_visita__lte=ultimo_dia, area='RURAL'
    ).count()

    castracoes_realizadas = Castracao.objects.filter(
        data_agendada__gte=primeiro_dia,
        data_agendada__lte=ultimo_dia,
        status__in=STATUS_CASTRACAO_EFETIVADA,
    ).select_related('animal')

    cao_macho = castracoes_realizadas.filter(animal__especie='CAO', animal__sexo='MACHO').count()
    cao_femea = castracoes_realizadas.filter(animal__especie='CAO', animal__sexo='FEMEA').count()
    gato_macho = castracoes_realizadas.filter(animal__especie='GATO', animal__sexo='MACHO').count()
    gato_femea = castracoes_realizadas.filter(animal__especie='GATO', animal__sexo='FEMEA').count()

    boletins_rotina = BoletimVacinacaoRaiva.objects.filter(
        data__gte=primeiro_dia, data__lte=ultimo_dia, tipo_vacinacao='ROTINA'
    )
    vacinacao_rotina = sum(b.total for b in boletins_rotina)

    animais_atendidos = Atendimento.objects.filter(
        data_atendimento__date__gte=primeiro_dia,
        data_atendimento__date__lte=ultimo_dia,
    ).count()

    total_visitas = visitas_urbana + visitas_rural
    total_animais = cao_macho + cao_femea + gato_macho + gato_femea + vacinacao_rotina + animais_atendidos

    return {
        'visitas_urbana': visitas_urbana,
        'visitas_rural': visitas_rural,
        'cao_macho': cao_macho,
        'cao_femea': cao_femea,
        'gato_macho': gato_macho,
        'gato_femea': gato_femea,
        'vacinacao_rotina': vacinacao_rotina,
        'teste_lva': '',
        'animais_atendidos': animais_atendidos,
        'suporte_pm': '',
        'total_visitas': total_visitas,
        'total_animais': total_animais,
    }


def _formatar(v):
    if v == '' or v is None:
        return '-'
    if isinstance(v, int) and v == 0:
        return '0'
    if isinstance(v, int) and v < 10:
        return f'0{v}'
    return str(v)


# Colunas do resumo anual, na ordem do formulário usado pelo setor
_COLUNAS_ANUAL = ['visitas_urbana', 'visitas_rural', 'cao_macho', 'cao_femea',
                  'gato_macho', 'gato_femea', 'vacinacao_rotina', None,
                  'animais_atendidos', None]   # None = coluna preenchida à mão


def _linha_de_valores(linha, rotulo, dados, cor_fundo=None, destaque=False):
    """Preenche uma linha do resumo anual (mês, quadrimestre ou ano)."""
    word.texto_celula(linha.cells[0], rotulo, 7.5, negrito=True, alinhamento=word.ESQUERDA)
    for celula, chave in zip(linha.cells[1:], _COLUNAS_ANUAL):
        valor = '-' if chave is None else _formatar(dados[chave])
        word.texto_celula(celula, valor, 8.5, negrito=destaque)
    for celula in linha.cells:
        if cor_fundo:
            word.sombrear(celula, cor_fundo)
    if not cor_fundo:
        word.sombrear(linha.cells[0], word.CINZA_FAIXA)


def _linha_de_totais(linha, dados, cor_fundo=None):
    """Linha logo abaixo de cada mês/quadrimestre/ano, com os dois totais."""
    word.texto_celula(linha.cells[0], '', 7.5)
    visitas = linha.cells[1].merge(linha.cells[2])
    word.texto_celula(visitas, f'TOTAL DE VISITAS: {_formatar(dados["total_visitas"])}',
                      7, negrito=True, cor=word.CINZA_TEXTO)
    animais = linha.cells[3].merge(linha.cells[10])
    word.texto_celula(animais, f'TOTAL DE ANIMAIS: {_formatar(dados["total_animais"])}',
                      7, negrito=True, cor=word.CINZA_TEXTO)
    if cor_fundo:
        for celula in (linha.cells[0], visitas, animais):
            word.sombrear(celula, cor_fundo)


@login_required
@permission_required(PERMISSAO_RELATORIOS, raise_exception=True)
def gerar_resumo_anual(request):
    ano = _ano_valido(request.GET.get('ano'), timezone.now().year)

    dados_meses = {}
    for mes in range(1, 13):
        dados_meses[mes] = _coleta_dados_mes(ano, mes)

    chaves = ['visitas_urbana', 'visitas_rural', 'cao_macho', 'cao_femea',
              'gato_macho', 'gato_femea', 'vacinacao_rotina', 'animais_atendidos',
              'total_visitas', 'total_animais']

    def somar(partes):
        # O total do ano usa a mesma composição dos totais mensais e quadrimestrais.
        return {chave: sum(parte[chave] for parte in partes) for chave in chaves}

    quadrimestres = {
        1: somar([dados_meses[m] for m in (1, 2, 3, 4)]),
        2: somar([dados_meses[m] for m in (5, 6, 7, 8)]),
        3: somar([dados_meses[m] for m in (9, 10, 11, 12)]),
    }
    anual = somar(quadrimestres.values())

    doc = word.novo_documento(f'Resumo de atividades – {ano}', margem_cm=1.2)
    word.titulo(doc, f'RESUMO DE ATIVIDADES – {ano}', 'Centro de Controle de Zoonoses / Casa Pet')

    # 2 linhas de cabeçalho + (mês + total) x 12 + (quadrimestre + total) x 3 + (ano + total)
    tabela = word.nova_tabela(doc, 2 + 12 * 2 + 3 * 2 + 2, 11, folga_vertical=35)

    cab1, cab2 = tabela.rows[0], tabela.rows[1]
    for linha in (cab1, cab2):
        word.repetir_cabecalho(linha)
    titulos = {0: 'ATIVIDADE / MÊS', 1: 'VISITAS ZONA URBANA', 2: 'VISITAS ZONA RURAL',
               7: 'VACINAÇÃO ANTIRRÁBICA (ROTINA)', 8: 'TESTE RÁPIDO DE LVA',
               9: 'ANIMAIS ATENDIDOS', 10: 'SUPORTE À POLÍCIA AMBIENTAL'}
    for coluna, rotulo in titulos.items():
        celula = cab1.cells[coluna].merge(cab2.cells[coluna])   # ocupa as duas linhas
        word.texto_celula(celula, rotulo, 6, negrito=True, cor='FFFFFF')
        word.sombrear(celula, word.AZUL)
    for inicio, rotulo in ((3, 'CASTRAÇÃO CANINA'), (5, 'CASTRAÇÃO FELINA')):
        celula = cab1.cells[inicio].merge(cab1.cells[inicio + 1])
        word.texto_celula(celula, rotulo, 7, negrito=True, cor='FFFFFF')
        word.sombrear(celula, word.AZUL)
        for coluna, sexo in ((inicio, 'MACHO'), (inicio + 1, 'FÊMEA')):
            word.texto_celula(cab2.cells[coluna], sexo, 7, negrito=True, cor='FFFFFF')
            word.sombrear(cab2.cells[coluna], word.AZUL)

    indice = 2
    for mes, nome in enumerate(MESES_PT, start=1):
        _linha_de_valores(tabela.rows[indice], nome, dados_meses[mes])
        _linha_de_totais(tabela.rows[indice + 1], dados_meses[mes])
        indice += 2
        if mes in (4, 8, 12):
            numero = mes // 4
            _linha_de_valores(tabela.rows[indice], f'{numero}º QUADRIMESTRE', quadrimestres[numero],
                              cor_fundo=word.AZUL_FAIXA, destaque=True)
            _linha_de_totais(tabela.rows[indice + 1], quadrimestres[numero], cor_fundo=word.AZUL_FAIXA)
            indice += 2
    _linha_de_valores(tabela.rows[indice], 'ANUAL', anual, cor_fundo='B8CCE4', destaque=True)
    _linha_de_totais(tabela.rows[indice + 1], anual, cor_fundo='B8CCE4')

    for linha in tabela.rows:
        word.nao_quebrar_linha(linha)
    word.larguras(tabela, [3.1, 1.75, 1.75, 1.3, 1.3, 1.3, 1.3, 1.9, 1.6, 1.65, 1.65])

    word.paragrafo(
        doc,
        'São contadas as castrações com o status Compareceu ou Realizada. '
        'As colunas "Teste rápido de LVA" e "Suporte à Polícia Ambiental" e o quadro '
        'da Casa Pet não têm cadastro no SisVet e são preenchidos à mão.',
        8, italico=True, cor=word.CINZA_TEXTO, antes=5)

    # --- Casa Pet: quadro em branco, para preenchimento manual ---
    p = word.paragrafo(doc, depois=6, alinhamento=word.CENTRO)
    p.paragraph_format.page_break_before = True
    word.escrever(p, 'CASA PET', 14, negrito=True, cor=word.AZUL)

    colunas_cp = ['MÊS', 'Nº DE CÃES ABRIGADOS', 'Nº DE CÃES RECOLHIDOS', 'Nº DE CÃES DOADOS',
                  'Nº DE ÓBITOS', 'Nº DE EUTANÁSIAS', 'Nº DE CÃES ADOTADOS EM FEIRAS']
    linhas_cp = (list(MESES_PT[:4]) + ['1º QUADRIMESTRE'] + list(MESES_PT[4:8]) + ['2º QUADRIMESTRE']
                 + list(MESES_PT[8:12]) + ['3º QUADRIMESTRE', 'ANUAL'])
    tabela_cp = word.nova_tabela(doc, 1 + len(linhas_cp), len(colunas_cp), folga_vertical=120)
    word.repetir_cabecalho(tabela_cp.rows[0])
    for celula, rotulo in zip(tabela_cp.rows[0].cells, colunas_cp):
        word.texto_celula(celula, rotulo, 7.5, negrito=True, cor='FFFFFF')
        word.sombrear(celula, word.AZUL)
    for linha, nome in zip(tabela_cp.rows[1:], linhas_cp):
        if nome == 'ANUAL':
            fundo = 'B8CCE4'
        elif 'QUADRIMESTRE' in nome:
            fundo = word.AZUL_FAIXA
        else:
            fundo = None
        word.texto_celula(linha.cells[0], nome, 8, negrito=True, alinhamento=word.ESQUERDA)
        for celula in linha.cells[1:]:
            word.texto_celula(celula, '', 8)
        for celula in linha.cells:
            if fundo:
                word.sombrear(celula, fundo)
        if not fundo:
            word.sombrear(linha.cells[0], word.CINZA_FAIXA)
    word.larguras(tabela_cp, [3.6] + [2.5] * 6)

    return word.resposta_docx(doc, f'resumo_anual_{ano}.docx')
