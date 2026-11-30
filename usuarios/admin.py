from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import PerfilUsuario


class PerfilUsuarioInline(admin.StackedInline):
    model = PerfilUsuario
    can_delete = False
    extra = 1
    max_num = 1
    verbose_name = 'Perfil no SisVet'
    verbose_name_plural = 'Perfil no SisVet'


class UsuarioAdmin(UserAdmin):
    """Cadastro de usuários com o perfil na mesma tela.

    O campo "Permissões do usuário" não é exibido: as permissões vêm somente do
    grupo, e o grupo é definido pelo perfil.
    """
    inlines = [PerfilUsuarioInline]
    list_display = ('username', 'first_name', 'last_name', 'perfil_do_usuario', 'is_active', 'is_superuser')
    list_filter = ('is_active', 'is_superuser', 'groups')

    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Informações pessoais', {'fields': ('first_name', 'last_name', 'email')}),
        ('Acesso', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups'),
            'description': 'O grupo é preenchido automaticamente pelo perfil escolhido na aba "Perfil no SisVet".',
        }),
        ('Datas importantes', {'fields': ('last_login', 'date_joined')}),
    )

    def get_inlines(self, request, obj=None):
        # Na inclusão o Django pede primeiro usuário e senha; o perfil vem em seguida.
        return self.inlines if obj else []

    @admin.display(description='Perfil')
    def perfil_do_usuario(self, obj):
        perfil = getattr(obj, 'perfil', None)
        if perfil:
            return perfil.get_tipo_display()
        return 'Administrador do sistema' if obj.is_superuser else '—'


admin.site.unregister(User)
admin.site.register(User, UsuarioAdmin)


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'tipo', 'ativo')
    search_fields = ('usuario__username', 'usuario__first_name', 'usuario__last_name')
    list_filter = ('tipo', 'ativo')
    autocomplete_fields = ['usuario']
