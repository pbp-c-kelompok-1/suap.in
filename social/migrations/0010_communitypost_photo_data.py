from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('social', '0009_seed_leaderboard_scans'),
    ]

    operations = [
        migrations.AddField(
            model_name='communitypost',
            name='photo_content_type',
            field=models.CharField(blank=True, default='', max_length=64),
        ),
        migrations.AddField(
            model_name='communitypost',
            name='photo_data',
            field=models.BinaryField(blank=True, null=True),
        ),
    ]
