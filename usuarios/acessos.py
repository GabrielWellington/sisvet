"""Controle de acesso do SisVet: os dois grupos e o que cada um pode fazer.

Este arquivo é o único lugar onde as permissões dos grupos são definidas.
O comando ``python manage.py configurar_acessos`` grava esta matriz no banco,
de modo que o painel (Autenticação e Autorização > Grupos) apenas reflete o
que está aqui.

Regras adotadas:
  * as permissões são dadas somente aos GRUPOS, nunca direto ao usuário;
  * o perfil do usuário (Administração ou Veterinária) define o grupo;
  * o superusuário (administrador do sistema) não depende de grupo.
"""
from django.contrib.auth.models import Group, Permission

GRUPO_ADMINISTRACAO = 'Administração'
GRUPO_VETERINARIA = 'Veterinária'

# Nomes com que os grupos foram criados à mão na implantação; o comando
# configurar_acessos renomeia para os nomes acima, mantendo os usuários.
NOMES_ANTIGOS = {
    'administracao': GRUPO_ADMINISTRACAO,
    'veterinaria': GRUPO_VETERINARIA,
}

# Tipo do perfil (usuarios.PerfilUsuario.tipo) -> grupo correspondente
GRUPO_POR_TIPO = {
    'ADMIN': GRUPO_ADMINISTRACAO,
    'VET': GRUPO_VETERINARIA,
}

TUDO = ('add', 'change', 'delete', 'view')   # incluir, alterar, excluir e consultar
CONSULTA = ('view',)                         # somente consultar

_CADASTROS = {
    'cadastros.tutor': TUDO,
    'cadastros.animal': TUDO,
    'cadastros.obitoanimal': TUDO,
}
_ATENDIMENTOS = {
    'atendimentos.atendimento': TUDO,
    'atendimentos.doenca': TUDO,
    'atendimentos.fotoatendimento': TUDO,
}
_DOCUMENTOS = {
    'documentos.documento': TUDO,
    'documentos.termoeutanasia': TUDO,
    'documentos.autorizacaoprocedimento': TUDO,
    'documentos.exame': TUDO,
    'documentos.outrodocumento': TUDO,
}

# Matriz de permissões: grupo -> {app.modelo: ações}
MATRIZ = {
    # Equipe do setor, no computador da administração.
    GRUPO_ADMINISTRACAO: {
        **_CADASTROS,
        **_ATENDIMENTOS,
        **_DOCUMENTOS,
        'castracoes.castracao': TUDO,
        'visitas.visita': TUDO,
        'vacinacoes.boletimvacinacaoraiva': TUDO,
    },
    # Veterinárias, nos computadores da triagem e do consultório.
    GRUPO_VETERINARIA: {
        **_CADASTROS,
        **_ATENDIMENTOS,
        **_DOCUMENTOS,
        'castracoes.castracao': CONSULTA,
    },
}

# Permissões próprias do SisVet (além de incluir/alterar/excluir/consultar)
PERMISSOES_ESPECIAIS = {
    GRUPO_ADMINISTRACAO: [],
    # As veterinárias dos dois turnos enxergam os atendimentos uma da outra.
    GRUPO_VETERINARIA: ['atendimentos.ver_todos_atendimentos'],
}


def _permissoes_do_grupo(nome):
    """Devolve os objetos Permission que o grupo deve ter, conforme a matriz."""
    encontradas = []
    faltando = []
    for rotulo, acoes in MATRIZ[nome].items():
        app, modelo = rotulo.split('.')
        for acao in acoes:
            codigo = f'{acao}_{modelo}'
            permissao = Permission.objects.filter(
                content_type__app_label=app, codename=codigo).first()
            (encontradas if permissao else faltando).append(permissao or f'{app}.{codigo}')
    for rotulo in PERMISSOES_ESPECIAIS[nome]:
        app, codigo = rotulo.split('.')
        permissao = Permission.objects.filter(
            content_type__app_label=app, codename=codigo).first()
        (encontradas if permissao else faltando).append(permissao or rotulo)
    return encontradas, faltando


def _renomear_grupos_antigos():
    for antigo, atual in NOMES_ANTIGOS.items():
        if not Group.objects.filter(name=atual).exists():
            Group.objects.filter(name=antigo).update(name=atual)


def aplicar_matriz(nome):
    """Cria o grupo, se preciso, e deixa suas permissões iguais às da matriz."""
    _renomear_grupos_antigos()
    grupo, criado = Group.objects.get_or_create(name=nome)
    permissoes, faltando = _permissoes_do_grupo(nome)
    antes = set(grupo.permissions.values_list('pk', flat=True))
    depois = {p.pk for p in permissoes}
    grupo.permissions.set(permissoes)
    return {
        'grupo': nome,
        'criado': criado,
        'total': len(depois),
        'adicionadas': len(depois - antes),
        'removidas': len(antes - depois),
        'nao_encontradas': faltando,
    }


def aplicar_matriz_em_todos():
    return [aplicar_matriz(nome) for nome in MATRIZ]


def obter_grupo(nome):
    """Devolve o grupo; se ele ainda não existir, cria já com as permissões padrão."""
    grupo = Group.objects.filter(name=nome).first()
    if grupo is None:
        aplicar_matriz(nome)
        grupo = Group.objects.get(name=nome)
    return grupo


def colocar_no_grupo_do_perfil(usuario, tipo):
    """Deixa o usuário somente no grupo que corresponde ao tipo do perfil."""
    grupo_certo = obter_grupo(GRUPO_POR_TIPO[tipo])
    outros = [nome for nome in MATRIZ if nome != grupo_certo.name]
    usuario.groups.remove(*Group.objects.filter(name__in=outros))
    usuario.groups.add(grupo_certo)
    return grupo_certo
