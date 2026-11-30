from rest_framework import serializers


class QuestSerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField()
    desc = serializers.CharField()
    tone = serializers.CharField(default='green')
    goal = serializers.IntegerField()
    val = serializers.IntegerField()
    xp = serializers.IntegerField()
    done = serializers.BooleanField(default=False)
    claimed = serializers.BooleanField(default=False)
    failed = serializers.BooleanField(default=False)


class DailyDataSerializer(serializers.Serializer):
    date = serializers.CharField()
    scans_today = serializers.IntegerField()
    used_grams = serializers.FloatField()
    budget_grams = serializers.FloatField()
    quests = QuestSerializer(many=True)
