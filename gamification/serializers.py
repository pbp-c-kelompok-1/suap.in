from rest_framework import serializers
from .models import Badge, GameProfile, UserBadge
from .services import TIERS, xp_progress


class BadgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Badge
        fields = ['id', 'code', 'name', 'description', 'icon', 'criteria_type', 'threshold']


class UserBadgeSerializer(serializers.ModelSerializer):
    badge = BadgeSerializer(read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = UserBadge
        fields = ['id', 'username', 'badge', 'earned_at']


class GameProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source='user.username', read_only=True)
    tier_name = serializers.SerializerMethodField()
    xp_percentage = serializers.SerializerMethodField()
    xp_current = serializers.SerializerMethodField()
    xp_needed = serializers.SerializerMethodField()

    class Meta:
        model = GameProfile
        fields = [
            'id',
            'username',
            'level',
            'total_xp',
            'current_streak',
            'record_streak',
            'streak_freezes',
            'last_activity_date',
            'tier_name',
            'xp_percentage',
            'xp_current',
            'xp_needed',
        ]

    def get_tier_name(self, obj):
        tiers = [name for min_lvl, name in TIERS if obj.level >= min_lvl]
        return tiers[-1] if tiers else 'Pemula Sadar'

    def get_xp_percentage(self, obj):
        prog = xp_progress(obj)
        return prog.get('percent', 0)

    def get_xp_current(self, obj):
        prog = xp_progress(obj)
        return prog.get('current', 0)

    def get_xp_needed(self, obj):
        prog = xp_progress(obj)
        return prog.get('needed', 100)
