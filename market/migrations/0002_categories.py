from django.db import migrations

def seed(apps,schema_editor):
    Category=apps.get_model('market','Category')
    for name,slug,icon in [('Транспорт','transport','car'),('Недвижимость','property','home'),('Электроника','electronics','phone'),('Для дома','home','chair'),('Одежда и обувь','fashion','shirt'),('Хобби и отдых','hobby','bike'),('Детские вещи','kids','toy'),('Услуги','services','bag')]:
        Category.objects.get_or_create(slug=slug,defaults={'name':name,'icon':icon})
class Migration(migrations.Migration):
    dependencies=[('market','0001_initial')]
    operations=[migrations.RunPython(seed,migrations.RunPython.noop)]
