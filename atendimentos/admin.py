from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import AutocompleteSelect
from django.urls import reverse
from django.utils.html import format_html

from cadastros.models import Animal, Tutor
from .models import Atendimento, Doenca, FotoAtendimento


@admin.register(Doenca)
class DoencaAdmin(admin.ModelAdmin):
    list_display = ('nome',)
    search_fields = ('nome',)


class AtendimentoAdminForm(forms.ModelForm):
    # O atendimento é ligado ao animal; o tutor não é gravado aqui. O campo
    # serve para a busca: escolhido o tutor, a lista mostra só os animais dele.
    tutor = forms.ModelChoiceField(
        queryset=Tutor.objects.all(),
        required=False,
        label='Tutor',
        help_text='Selecione o tutor para listar somente os animais dele.',
        widget=AutocompleteSelect(Animal._meta.get_field('tutor'), admin.site),
    )

    class Meta:
        model = Atendimento
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'doenca_confirmada' in self.fields:
            self.fields['doenca_confirmada'].queryset = Doenca.objects.all()
        if self.instance and self.instance.pk and self.instance.animal_id:
            self.fields['tutor'].initial = self.instance.animal.tutor_id

    def clean(self):
        dados = super().clean()
        tutor = dados.get('tutor')
        animal = dados.get('animal')
        if tutor and animal and animal.tutor_id != tutor.pk:
            self.add_error('animal', 'O animal selecionado não pertence ao tutor informado.')
        return dados


class FotoAtendimentoInline(admin.TabularInline):
    model = FotoAtendimento
    extra = 1
    verbose_name = 'Foto'
    verbose_name_plural = 'Fotos do atendimento'
    readonly_fields = ('criado_em',)


@admin.register(Atendimento)
class AtendimentoAdmin(admin.ModelAdmin):
    form = AtendimentoAdminForm
    list_display = ('animal', 'tutor_do_animal', 'veterinaria', 'data_atendimento', 'status')
    list_select_related = ('animal', 'animal__tutor', 'veterinaria')
    search_fields = ('animal__nome', 'animal__tutor__nome', 'animal__tutor__cpf',
                     'animal__tutor__telefone', 'veterinaria__username')
    list_filter = ('status', 'data_atendimento', 'veterinaria')
    readonly_fields = ('data_atendimento', 'veterinaria', 'link_ficha_animal')
    date_hierarchy = 'data_atendimento'
    inlines = [FotoAtendimentoInline]
    autocomplete_fields = ['animal']

    class Media:
        js = ('js/filtra_animais_por_tutor.js',)

    @admin.display(description='Tutor', ordering='animal__tutor__nome')
    def tutor_do_animal(self, obj):
        return obj.animal.tutor

    def get_fieldsets(self, request, obj=None):
        if obj is None:
            return (
                ('Informações principais', {
                    'fields': ('tutor', 'animal', 'veterinaria', 'status')
                }),
                ('Triagem', {
                    'fields': (
                        'queixa_principal',
                        'historico_clinico',
                        'sintomas',
                        'peso_no_atendimento',
                        'temperatura',
                    )
                }),
                ('Conclusão clínica', {
                    'fields': (
                        'diagnostico',
                        'tratamento',
                        'observacoes',
                        'doenca_confirmada',
                    )
                }),
            )
        return (
            ('Informações principais', {
                'fields': ('tutor', 'animal', 'link_ficha_animal', 'veterinaria', 'status')
            }),
            ('Triagem', {
                'fields': (
                    'queixa_principal',
                    'historico_clinico',
                    'sintomas',
                    'peso_no_atendimento',
                    'temperatura',
                )
            }),
            ('Conclusão clínica', {
                'fields': (
                    'diagnostico',
                    'tratamento',
                    'observacoes',
                    'doenca_confirmada',
                )
            }),
        )

    def link_ficha_animal(self, obj):
        if obj and obj.animal_id:
            url = reverse('admin:cadastros_animal_change', args=[obj.animal_id])
            return format_html(
                '<a href="{}" target="_blank" style="background:#17a2b8;color:#fff;padding:6px 12px;border-radius:4px;text-decoration:none;font-weight:500;">'
                'Abrir a ficha completa do animal (atendimentos, castrações, documentos, visitas e óbito)'
                '</a>',
                url
            )
        return ''

    link_ficha_animal.short_description = 'Ficha do animal'

    def save_model(self, request, obj, form, change):
        if not obj.veterinaria_id:
            obj.veterinaria = request.user
        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        qs = super().get_queryset(request)

        # O superusuário e quem tem a permissão "ver todos os atendimentos"
        # (grupo Veterinária) enxergam os registros dos dois turnos; os demais,
        # somente os atendimentos que eles mesmos registraram.
        if request.user.is_superuser or request.user.has_perm('atendimentos.ver_todos_atendimentos'):
            return qs

        return qs.filter(veterinaria=request.user)

    # A seleção de animais pelo campo de busca (autocomplete) já lista apenas
    # animais ativos (ver AnimalAdmin.get_queryset). O formulário aceita o animal
    # já gravado, permitindo editar registros antigos de animais que faleceram.


@admin.register(FotoAtendimento)
class FotoAtendimentoAdmin(admin.ModelAdmin):
    list_display = ('atendimento', 'descricao', 'criado_em')
    search_fields = ('atendimento__animal__nome', 'descricao')
    list_filter = ('criado_em',)