from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('visitas', '0004_alter_visita_animal_alter_visita_area_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='visita',
            name='setor',
            field=models.CharField(blank=True, max_length=20, null=True, verbose_name='Setor'),
        ),
    ]