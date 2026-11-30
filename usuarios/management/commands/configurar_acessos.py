from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

from usuarios.acessos import GRUPO_POR_TIPO, MATRIZ, aplicar_matriz_em_todos
from usuarios.models import PerfilUsuario


class Command(BaseCommand):
    help = (
        'Deixa os acessos no padrão do SisVet: grava as permissões dos grupos, '
        'retira permissões dadas direto aos usuários e cria o perfil de quem '
        'já está em um grupo. Pode ser executado quantas vezes for preciso.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--simular', action='store_true',
            help='Mostra o que seria feito, sem gravar nada no banco.')

    def handle(self, *args, **opcoes):
        simular = opcoes['simular']
        with transaction.atomic():
            self._grupos()
            self._usuarios()
            if simular:
                transaction.set_rollback(True)
        if simular:
            self.stdout.write(self.style.WARNING('\nSimulação: nada foi gravado.'))
        else:
            self.stdout.write(self.style.SUCCESS('\nAcessos configurados.'))

    def _grupos(self):
        self.stdout.write('Grupos')
        for r in aplicar_matriz_em_todos():
            situacao = 'criado' if r['criado'] else 'já existia'
            self.stdout.write(
                f"  {r['grupo']}: {r['total']} permissões ({situacao}; "
                f"{r['adicionadas']} adicionadas, {r['removidas']} removidas)")
            for nome in r['nao_encontradas']:
                self.stdout.write(self.style.WARNING(
                    f'    permissão não encontrada: {nome} (execute "migrate" antes)'))

    def _usuarios(self):
        self.stdout.write('Usuários')
        tipo_por_grupo = {grupo: tipo for tipo, grupo in GRUPO_POR_TIPO.items()}
        for usuario in User.objects.order_by('username'):
            if usuario.is_superuser:
                self.stdout.write(f'  {usuario.username}: superusuário (não depende de grupo)')
                continue

            avulsas = usuario.user_permissions.count()
            if avulsas:
                usuario.user_permissions.clear()

            perfil = PerfilUsuario.objects.filter(usuario=usuario).first()
            grupos = list(usuario.groups.filter(name__in=MATRIZ).values_list('name', flat=True))
            if perfil:
                perfil.save()   # confere grupo, acesso ao painel e situação da conta
                resultado = f'perfil {perfil.get_tipo_display()}'
            elif len(grupos) == 1:
                perfil = PerfilUsuario.objects.create(
                    usuario=usuario, tipo=tipo_por_grupo[grupos[0]], ativo=usuario.is_active)
                resultado = f'perfil {perfil.get_tipo_display()} criado a partir do grupo'
            else:
                resultado = 'SEM PERFIL: defina o perfil em Usuários (está em %d grupos do SisVet)' % len(grupos)

            self.stdout.write(
                f'  {usuario.username}: {resultado}; '
                f'{avulsas} permissões avulsas removidas')
