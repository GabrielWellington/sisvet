from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone


class Tutor(models.Model):
    nome = models.CharField(max_length=100, verbose_name='Nome')
    cpf = models.CharField(max_length=14, blank=True, null=True, verbose_name='CPF')
    telefone = models.CharField(max_length=20, verbose_name='Telefone')
    endereco = models.TextField(blank=True, null=True, verbose_name='Endereço')
    observacoes = models.TextField(blank=True, null=True, verbose_name='Observações')

    class Meta:
        verbose_name = 'tutor'
        verbose_name_plural = 'tutores'
        ordering = ['nome']

    def clean(self):
        if self.nome:
            duplicados = Tutor.objects.filter(nome__iexact=self.nome.strip())
            if self.pk:
                duplicados = duplicados.exclude(pk=self.pk)
            if duplicados.exists():
                raise ValidationError(
                    f'Já existe um tutor cadastrado com o nome “{self.nome.strip()}”. '
                    f'Pesquise o cadastro existente antes de criar outro. '
                    f'Se for outra pessoa com o mesmo nome, acrescente um diferencial '
                    f'ao nome (o bairro ou um apelido, por exemplo).'
                )

    def __str__(self):
        return self.nome


class Animal(models.Model):
    ESPECIE_CHOICES = [
        ('CAO', 'Cão'),
        ('GATO', 'Gato'),
        ('OUTRO', 'Outro'),
    ]

    SEXO_CHOICES = [
        ('MACHO', 'Macho'),
        ('FEMEA', 'Fêmea'),
    ]

    STATUS_CHOICES = [
        ('ATIVO', 'Ativo'),
        ('FALECIDO', 'Falecido'),
    ]

    tutor = models.ForeignKey(Tutor, on_delete=models.CASCADE, related_name='animais', verbose_name='Tutor')
    nome = models.CharField(
        max_length=100, blank=True, verbose_name='Nome',
        help_text='Pode ficar em branco quando o nome não for conhecido.')
    especie = models.CharField(max_length=10, choices=ESPECIE_CHOICES, verbose_name='Espécie')
    especie_outro = models.CharField(max_length=50, blank=True, null=True, verbose_name='Outra espécie')
    sexo = models.CharField(max_length=10, choices=SEXO_CHOICES, verbose_name='Sexo')
    raca = models.CharField(max_length=50, blank=True, null=True, verbose_name='Raça')
    idade_aproximada = models.CharField(max_length=50, blank=True, null=True, verbose_name='Idade aproximada')
    peso = models.DecimalField(max_digits=5, decimal_places=2, blank=True, null=True, verbose_name='Peso (kg)')
    cor = models.CharField(max_length=50, blank=True, null=True, verbose_name='Cor')
    observacoes = models.TextField(blank=True, null=True, verbose_name='Observações')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ATIVO', verbose_name='Status')

    def clean(self):
        
        if self.especie == 'OUTRO' and not self.especie_outro:
            raise ValidationError({'especie_outro': 'Informe qual é a espécie quando selecionar “Outro”.'})

        if self.especie != 'OUTRO':
            self.especie_outro = None

    def marcar_como_falecido(self, origem, tipo, motivo=None, observacoes=None, data_obito=None):
        """Registra o óbito do animal (no máximo um por animal) e atualiza o status."""
        self.status = 'FALECIDO'
        self.save(update_fields=['status'])

        ObitoAnimal.objects.update_or_create(
            animal=self,
            defaults={
                'tutor': self.tutor,
                'origem': origem,
                'tipo': tipo,
                'motivo': motivo,
                'observacoes': observacoes,
                'data_obito': data_obito or timezone.localdate(),
            }
        )

    def esta_ativo(self):
        return self.status == 'ATIVO'

    class Meta:
        verbose_name = 'animal'
        verbose_name_plural = 'animais'
        ordering = ['nome']

    def __str__(self):
        especie_display = self.get_especie_display() if self.especie != 'OUTRO' else self.especie_outro or 'Outro'
        if self.nome:
            return f'{self.nome} ({especie_display})'
        # Sem nome, o tutor é o que permite reconhecer o animal nas buscas.
        return f'Sem nome ({especie_display}) – tutor: {self.tutor.nome}'


class ObitoAnimal(models.Model):
    ORIGEM_CHOICES = [
        ('ATENDIMENTO', 'Atendimento'),
        ('CASTRACAO', 'Castração'),
        ('VISITA', 'Visita'),
        ('OUTRO', 'Outro'),
    ]

    TIPO_CHOICES = [
        ('OBITO', 'Óbito natural'),
        ('EUTANASIA', 'Eutanásia'),
    ]

    animal = models.ForeignKey(
        Animal,
        on_delete=models.CASCADE,
        related_name='obitos',
        verbose_name='Animal'
    )

    tutor = models.ForeignKey(
        Tutor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name='Tutor'
    )

    data_obito = models.DateField(
        default=timezone.localdate,
        verbose_name='Data do óbito',
        help_text='Data em que o óbito ocorreu (pode ser diferente da data de registro).'
    )

    origem = models.CharField(
        max_length=20,
        choices=ORIGEM_CHOICES,
        verbose_name='Origem'
    )

    tipo = models.CharField(
        max_length=20,
        choices=TIPO_CHOICES,
        verbose_name='Tipo'
    )

    motivo = models.TextField(blank=True, null=True, verbose_name='Motivo')
    observacoes = models.TextField(blank=True, null=True, verbose_name='Observações')

    class Meta:
        verbose_name = 'óbito de animal'
        verbose_name_plural = 'óbitos de animais'
        ordering = ['-data_obito']

    def clean(self):
        erros = {}
        if self.animal_id:
            repetido = ObitoAnimal.objects.filter(animal_id=self.animal_id)
            if self.pk:
                repetido = repetido.exclude(pk=self.pk)
            if repetido.exists():
                erros['animal'] = 'Já existe um óbito registrado para este animal.'
            if self.tutor_id and self.animal.tutor_id != self.tutor_id:
                erros['tutor'] = 'O tutor informado não é o tutor deste animal.'
        if self.data_obito and self.data_obito > timezone.localdate():
            erros['data_obito'] = 'A data do óbito não pode estar no futuro.'
        if erros:
            raise ValidationError(erros)

    def __str__(self):
        return f'{self.animal} - {self.get_tipo_display()}'
    