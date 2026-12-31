"""Apunta al organizador como jugador en los partidos creados antes de este cambio."""
from django.db import migrations


def apuntar_organizadores(apps, schema_editor):
    Partido = apps.get_model('db', 'Partido')
    Inscripcion = apps.get_model('db', 'Inscripcion')
    for partido in Partido.objects.all():
        Inscripcion.objects.get_or_create(
            partido=partido,
            jugador_id=partido.organizador_id,
            defaults={'estado': 'pagado'},
        )


class Migration(migrations.Migration):

    dependencies = [
        ('db', '0002_inscripcion'),
    ]

    operations = [
        migrations.RunPython(apuntar_organizadores, migrations.RunPython.noop),
    ]
