from io import StringIO

from django.contrib.auth.models import Group, Permission, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .acessos import GRUPO_ADMINISTRACAO, GRUPO_VETERINARIA, aplicar_matriz_em_todos
from .models import PerfilUsuario


def novo_usuario(nome, tipo=None, **extra):
    usuario = User.objects.create_user(nome, password='senha-forte-123', **extra)
    if tipo:
        PerfilUsuario.objects.create(usuario=usuario, tipo=tipo)
    return User.objects.get(pk=usuario.pk)   # recarrega, sem cache de permissões


class PerfilUsuarioTests(TestCase):
    def test_perfil_inativo_bloqueia_o_login(self):
        usuario = User.objects.create_user('vet', password='senha-forte-123', is_staff=True)
        PerfilUsuario.objects.create(usuario=usuario, tipo='VET', ativo=False)
        usuario.refresh_from_db()
        self.assertFalse(usuario.is_active)
        self.assertFalse(self.client.login(username='vet', password='senha-forte-123'))

    def test_reativar_o_perfil_libera_o_login(self):
        usuario = User.objects.create_user('vet', password='senha-forte-123')
        perfil = PerfilUsuario.objects.create(usuario=usuario, tipo='VET', ativo=False)
        perfil.ativo = True
        perfil.save()
        self.assertTrue(self.client.login(username='vet', password='senha-forte-123'))

    def test_login_com_credenciais_validas_e_invalidas(self):
        User.objects.create_user('vet', password='senha-forte-123', is_staff=True)
        url = reverse('admin:login')
        ok = self.client.post(url, {'username': 'vet', 'password': 'senha-forte-123', 'next': '/admin/'})
        self.assertEqual(ok.status_code, 302)
        self.client.logout()
        erro = self.client.post(url, {'username': 'vet', 'password': 'errada', 'next': '/admin/'})
        self.assertEqual(erro.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_sem_destino_leva_ao_painel(self):
        User.objects.create_user('vet', password='senha-forte-123', is_staff=True)
        resposta = self.client.post(reverse('admin:login'), {'username': 'vet', 'password': 'senha-forte-123'})
        self.assertRedirects(resposta, '/admin/', fetch_redirect_response=False)

    def test_perfil_define_o_grupo_e_libera_o_painel(self):
        usuario = novo_usuario('ana', 'VET')
        self.assertTrue(usuario.is_staff)
        self.assertEqual(list(usuario.groups.values_list('name', flat=True)), [GRUPO_VETERINARIA])

    def test_trocar_o_perfil_troca_o_grupo(self):
        usuario = novo_usuario('ana', 'VET')
        usuario.perfil.tipo = 'ADMIN'
        usuario.perfil.save()
        self.assertEqual(list(usuario.groups.values_list('name', flat=True)), [GRUPO_ADMINISTRACAO])


class MatrizDePermissoesTests(TestCase):
    """O que cada grupo pode fazer (usuarios/acessos.py)."""

    def setUp(self):
        self.vet = novo_usuario('vet', 'VET')
        self.adm = novo_usuario('adm', 'ADMIN')

    def test_veterinaria_registra_atendimentos_e_cadastros(self):
        for permissao in ('atendimentos.add_atendimento', 'atendimentos.change_atendimento',
                          'cadastros.add_tutor', 'cadastros.add_animal', 'cadastros.add_obitoanimal',
                          'documentos.add_outrodocumento', 'atendimentos.ver_todos_atendimentos'):
            self.assertTrue(self.vet.has_perm(permissao), permissao)

    def test_veterinaria_apenas_consulta_castracoes(self):
        self.assertTrue(self.vet.has_perm('castracoes.view_castracao'))
        for acao in ('add', 'change', 'delete'):
            self.assertFalse(self.vet.has_perm(f'castracoes.{acao}_castracao'), acao)

    def test_veterinaria_nao_acessa_visitas_nem_vacinacao(self):
        self.assertFalse(self.vet.has_perm('visitas.view_visita'))
        self.assertFalse(self.vet.has_perm('vacinacoes.view_boletimvacinacaoraiva'))

    def test_administracao_gerencia_castracoes_visitas_e_vacinacao(self):
        for permissao in ('castracoes.add_castracao', 'castracoes.change_castracao',
                          'castracoes.delete_castracao', 'visitas.add_visita',
                          'vacinacoes.add_boletimvacinacaoraiva', 'cadastros.add_tutor'):
            self.assertTrue(self.adm.has_perm(permissao), permissao)

    def test_nenhum_grupo_administra_usuarios(self):
        for usuario in (self.vet, self.adm):
            for permissao in ('auth.add_user', 'auth.change_user', 'auth.change_group',
                              'usuarios.change_perfilusuario'):
                self.assertFalse(usuario.has_perm(permissao), permissao)

    def test_menu_da_veterinaria_nao_mostra_visitas(self):
        self.client.force_login(self.vet)
        self.assertEqual(self.client.get(reverse('admin:atendimentos_atendimento_changelist')).status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:visitas_visita_changelist')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:castracoes_castracao_add')).status_code, 403)
        self.assertEqual(self.client.get(reverse('admin:auth_user_changelist')).status_code, 403)


class ConfigurarAcessosTests(TestCase):
    """Comando que deixa um banco já em uso no padrão de acessos."""

    def setUp(self):
        aplicar_matriz_em_todos()
        # Situação encontrada no servidor: conta no grupo, sem perfil e com
        # permissões marcadas direto no usuário.
        self.usuario = User.objects.create_user('consultorio', password='x', is_staff=True)
        self.usuario.groups.add(Group.objects.get(name=GRUPO_VETERINARIA))
        self.usuario.user_permissions.add(*Permission.objects.filter(
            codename__in=['add_castracao', 'add_contenttype', 'view_atendimento']))

    def executar(self, *args):
        saida = StringIO()
        call_command('configurar_acessos', *args, stdout=saida)
        return saida.getvalue()

    def test_retira_permissoes_avulsas_e_cria_o_perfil(self):
        self.executar()
        usuario = User.objects.get(pk=self.usuario.pk)
        self.assertEqual(usuario.user_permissions.count(), 0)
        self.assertEqual(usuario.perfil.tipo, 'VET')
        self.assertFalse(usuario.has_perm('castracoes.add_castracao'))
        self.assertTrue(usuario.has_perm('atendimentos.add_atendimento'))

    def test_recoloca_no_grupo_as_permissoes_da_matriz(self):
        grupo = Group.objects.get(name=GRUPO_VETERINARIA)
        grupo.permissions.clear()
        self.executar()
        self.assertTrue(User.objects.get(pk=self.usuario.pk).has_perm('atendimentos.add_atendimento'))

    def test_simulacao_nao_grava_nada(self):
        saida = self.executar('--simular')
        self.assertIn('nada foi gravado', saida)
        self.assertEqual(self.usuario.user_permissions.count(), 3)
        self.assertFalse(PerfilUsuario.objects.filter(usuario=self.usuario).exists())

    def test_renomeia_os_grupos_criados_na_implantacao(self):
        Group.objects.filter(name=GRUPO_VETERINARIA).update(name='veterinaria')
        self.executar()
        self.assertFalse(Group.objects.filter(name='veterinaria').exists())
        usuario = User.objects.get(pk=self.usuario.pk)
        self.assertEqual(list(usuario.groups.values_list('name', flat=True)), [GRUPO_VETERINARIA])

    def test_superusuario_nao_e_alterado(self):
        admin = User.objects.create_superuser('admin', 'a@exemplo.com', 'x')
        self.executar()
        self.assertFalse(PerfilUsuario.objects.filter(usuario=admin).exists())
