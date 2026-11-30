import io
import tempfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from cadastros.models import Animal, Tutor
from usuarios.models import PerfilUsuario
from .models import Atendimento, FotoAtendimento


def imagem_png():
    buffer = io.BytesIO()
    Image.new('RGB', (10, 10), 'white').save(buffer, 'PNG')
    return SimpleUploadedFile('foto.png', buffer.getvalue(), content_type='image/png')


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class AtendimentoPainelTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'a@exemplo.com', 'senha-forte-123')
        tutor = Tutor.objects.create(nome='Ana Reis', telefone='14999990000')
        self.animal = Animal.objects.create(tutor=tutor, nome='Bidu', especie='CAO', sexo='MACHO')
        self.url_add = reverse('admin:atendimentos_atendimento_add')

    def dados(self, **extra):
        base = {
            'animal': self.animal.pk, 'status': 'ABERTO', 'queixa_principal': 'Vômito',
            'historico_clinico': '', 'sintomas': '', 'peso_no_atendimento': '', 'temperatura': '',
            'diagnostico': '', 'tratamento': '', 'observacoes': '', 'doenca_confirmada': '',
            'fotos-TOTAL_FORMS': '1', 'fotos-INITIAL_FORMS': '0',
            'fotos-MIN_NUM_FORMS': '0', 'fotos-MAX_NUM_FORMS': '1000',
            'fotos-0-descricao': '',
        }
        base.update(extra)
        return base

    def test_registra_atendimento_com_foto_e_responsavel(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(self.url_add, self.dados(**{'fotos-0-imagem': imagem_png()}))
        self.assertEqual(resposta.status_code, 302)
        atendimento = Atendimento.objects.get()
        self.assertEqual(atendimento.veterinaria, self.admin)
        self.assertEqual(FotoAtendimento.objects.filter(atendimento=atendimento).count(), 1)

    def test_queixa_principal_e_obrigatoria(self):
        self.client.force_login(self.admin)
        resposta = self.client.post(self.url_add, self.dados(queixa_principal=''))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Atendimento.objects.count(), 0)

    def test_arquivo_que_nao_e_imagem_e_rejeitado(self):
        self.client.force_login(self.admin)
        falso = SimpleUploadedFile('foto.png', b'nao e imagem', content_type='image/png')
        resposta = self.client.post(self.url_add, self.dados(**{'fotos-0-imagem': falso}))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Atendimento.objects.count(), 0)

    def test_edicao_de_atendimento_de_animal_que_faleceu(self):
        atendimento = Atendimento.objects.create(animal=self.animal, veterinaria=self.admin, queixa_principal='Tosse')
        self.animal.status = 'FALECIDO'
        self.animal.save()
        self.client.force_login(self.admin)
        url = reverse('admin:atendimentos_atendimento_change', args=[atendimento.pk])
        dados = self.dados(status='FINALIZADO', queixa_principal='Tosse')
        dados['fotos-TOTAL_FORMS'] = '0'
        resposta = self.client.post(url, dados)
        self.assertEqual(resposta.status_code, 302)
        atendimento.refresh_from_db()
        self.assertEqual(atendimento.status, 'FINALIZADO')


class TutorNoAtendimentoTests(TestCase):
    """O campo Tutor do formulário serve para filtrar e conferir o animal."""

    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'a@exemplo.com', 'senha-forte-123')
        self.ana = Tutor.objects.create(nome='Ana Reis', telefone='14999990000')
        self.bruno = Tutor.objects.create(nome='Bruno Dias', telefone='14999991111')
        self.bidu = Animal.objects.create(tutor=self.ana, nome='Bidu', especie='CAO', sexo='MACHO')
        self.mimi = Animal.objects.create(tutor=self.bruno, nome='Mimi', especie='GATO', sexo='FEMEA')
        self.url_add = reverse('admin:atendimentos_atendimento_add')
        self.client.force_login(self.admin)

    def dados(self, **extra):
        base = {
            'tutor': '', 'animal': self.bidu.pk, 'status': 'ABERTO', 'queixa_principal': 'Vômito',
            'historico_clinico': '', 'sintomas': '', 'peso_no_atendimento': '', 'temperatura': '',
            'diagnostico': '', 'tratamento': '', 'observacoes': '', 'doenca_confirmada': '',
            'fotos-TOTAL_FORMS': '0', 'fotos-INITIAL_FORMS': '0',
            'fotos-MIN_NUM_FORMS': '0', 'fotos-MAX_NUM_FORMS': '1000',
        }
        base.update(extra)
        return base

    def test_formulario_tem_o_campo_tutor(self):
        resposta = self.client.get(self.url_add)
        self.assertContains(resposta, 'id="id_tutor"')

    def test_aceita_animal_do_tutor_informado(self):
        resposta = self.client.post(self.url_add, self.dados(tutor=self.ana.pk))
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Atendimento.objects.get().animal, self.bidu)

    def test_tutor_e_opcional(self):
        resposta = self.client.post(self.url_add, self.dados())
        self.assertEqual(resposta.status_code, 302)

    def test_rejeita_animal_de_outro_tutor(self):
        resposta = self.client.post(self.url_add, self.dados(tutor=self.bruno.pk))
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(Atendimento.objects.count(), 0)
        self.assertIn('animal', resposta.context['adminform'].form.errors)

    def test_busca_de_animais_e_filtrada_pelo_tutor(self):
        consulta = {'term': '', 'app_label': 'atendimentos', 'model_name': 'atendimento',
                    'field_name': 'animal', 'tutor_id': self.ana.pk}
        resposta = self.client.get(reverse('admin:autocomplete'), consulta)
        nomes = [item['text'] for item in resposta.json()['results']]
        self.assertEqual(len(nomes), 1)
        self.assertIn('Bidu', nomes[0])

    def test_edicao_mostra_o_tutor_do_animal(self):
        atendimento = Atendimento.objects.create(animal=self.bidu, veterinaria=self.admin, queixa_principal='Tosse')
        url = reverse('admin:atendimentos_atendimento_change', args=[atendimento.pk])
        formulario = self.client.get(url).context['adminform'].form
        self.assertEqual(formulario.fields['tutor'].initial, self.ana.pk)


class ListagemPorResponsavelTests(TestCase):
    """Quem enxerga quais atendimentos na listagem."""

    def setUp(self):
        tutor = Tutor.objects.create(nome='Ana Reis', telefone='14999990000')
        animal = Animal.objects.create(tutor=tutor, nome='Bidu', especie='CAO', sexo='MACHO')
        self.vet_manha = User.objects.create_user('vet.manha', password='x')
        self.vet_tarde = User.objects.create_user('vet.tarde', password='x')
        self.administracao = User.objects.create_user('administracao', password='x')
        PerfilUsuario.objects.create(usuario=self.vet_manha, tipo='VET')
        PerfilUsuario.objects.create(usuario=self.vet_tarde, tipo='VET')
        PerfilUsuario.objects.create(usuario=self.administracao, tipo='ADMIN')
        Atendimento.objects.create(animal=animal, veterinaria=self.vet_manha, queixa_principal='Queixa da manhã')
        Atendimento.objects.create(animal=animal, veterinaria=self.vet_tarde, queixa_principal='Queixa da tarde')
        self.url = reverse('admin:atendimentos_atendimento_changelist')

    def total_listado(self, usuario):
        self.client.force_login(usuario)
        return self.client.get(self.url).context['cl'].result_count

    def test_veterinaria_ve_os_atendimentos_dos_dois_turnos(self):
        self.assertEqual(self.total_listado(self.vet_manha), 2)
        self.assertEqual(self.total_listado(self.vet_tarde), 2)

    def test_quem_nao_tem_a_permissao_ve_somente_os_proprios(self):
        # A Administração não recebe "ver todos os atendimentos".
        self.assertEqual(self.total_listado(self.administracao), 0)

    def test_superusuario_ve_todos(self):
        admin = User.objects.create_superuser('admin', 'a@exemplo.com', 'senha-forte-123')
        self.assertEqual(self.total_listado(admin), 2)
