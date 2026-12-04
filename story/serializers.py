from rest_framework import serializers
from django.contrib.auth.models import User
from .models import StoryComic, StoryPage, FriendChallenge, MilestoneReward


class StoryPageSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoryPage
        fields = [
            'id', 'position', 'title', 'scene', 'narration',
            'speaker_one', 'dialogue_one', 'speaker_two', 'dialogue_two',
            'takeaway', 'action', 'source_label', 'source_url'
        ]


class StoryComicSerializer(serializers.ModelSerializer):
    pages = StoryPageSerializer(many=True, read_only=True)
    is_unlocked = serializers.SerializerMethodField()

    class Meta:
        model = StoryComic
        fields = ['id', 'bab', 'title', 'description', 'unlock_level', 'total_pages', 'is_published', 'is_unlocked', 'pages']

    def get_is_unlocked(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return obj.unlock_level <= 1
        try:
            user_level = request.user.game_profile.level
            return user_level >= obj.unlock_level
        except Exception:
            return obj.unlock_level <= 1


class FriendChallengeSerializer(serializers.ModelSerializer):
    challenger_name = serializers.CharField(source='challenger.username', read_only=True)
    opponent_name = serializers.CharField(source='opponent.username', read_only=True)
    winner_name = serializers.CharField(source='winner.username', read_only=True, default=None)

    class Meta:
        model = FriendChallenge
        fields = [
            'id', 'challenger_name', 'opponent_name', 'metric',
            'duration_days', 'status', 'winner_name',
            'created_at', 'started_at', 'ends_at'
        ]


class MilestoneRewardSerializer(serializers.ModelSerializer):
    class Meta:
        model = MilestoneReward
        fields = ['id', 'code']
