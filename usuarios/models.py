from django.db import models
from django.contrib.auth.models import User


class PerfilUsuario(models.Model):
    """Papel do usuário no setor.

    O perfil é o ponto único de configuração do acesso: ao ser salvo, coloca o
    usuário no grupo correspondente (Administração ou Veterinária), libera a
    entrada no painel e, se estiver marcado como inativo, bloqueia o login.
    As permissões ficam nos grupos (ver usuarios/acessos.py).
    """

    TIPO_CHOICES = [
        ('ADMIN', 'Administração'),
        ('VET', 'Veterinária'),
    ]

    usuario = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='perfil', verbose_name='Usuário')
    tipo = models.CharField(
        max_length=10, choices=TIPO_CHOICES, verbose_name='Perfil',
        help_text='Define o grupo de permissões do usuário.')
    ativo = models.BooleanField(
        default=True, verbose_name='Ativo',
        help_text='Desmarque para bloquear o acesso de quem deixou o setor.')

    class Meta:
        verbose_name = 'perfil de usuário'
        verbose_name_plural = 'perfis de usuário'

    def save(self, *args, **kwargs):
        from .acessos import colocar_no_grupo_do_perfil

        super().save(*args, **kwargs)
        usuario = self.usuario
        colocar_no_grupo_do_perfil(usuario, self.tipo)

        # O painel só aceita usuários marcados como "membro da equipe", e a
        # autenticação do Django recusa usuários inativos.
        campos = []
        if not usuario.is_staff:
            usuario.is_staff = True
            campos.append('is_staff')
        if usuario.is_active != self.ativo:
            usuario.is_active = self.ativo
            campos.append('is_active')
        if campos:
            usuario.save(update_fields=campos)

    def __str__(self):
        return f'{self.usuario.username} - {self.get_tipo_display()}'
