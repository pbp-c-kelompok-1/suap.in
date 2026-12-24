from datetime import timedelta

from django.utils import timezone
from django.utils.html import strip_tags
from rest_framework import serializers

from gamification import services
from gamification.models import Badge, GameProfile, UserBadge


convert_to_slug = lambda s: s.lower().replace(" ", "-")

class BadgeSerializer(serializers.ModelSerializer):
    material = serializers.SerializerMethodField()
    rarity = serializers.SerializerMethodField()

    class Meta:
        model = Badge
        fields = ['code', 'name', 'description', 'icon', 'criteria_type',
                  'threshold', 'material', 'rarity']
        read_only_fields = ['code']

    def get_material(self, obj):
        return services.badge_material_from_threshold(obj.criteria_type, obj.threshold)

    def get_rarity(self, obj):
        return services.badge_rarity(obj.criteria_type, obj.threshold)

    def validate_name(self, value):
        value = strip_tags(value).strip()
        if not value:
            raise serializers.ValidationError("Nama lencana tidak boleh kosong.")
        return value

    def validate_description(self, value):
        return strip_tags(value).strip()

    def validate_icon(self, value):
        return strip_tags(value).strip() or 'badge'

    def validate_threshold(self, value):
        if value < 1:
            raise serializers.ValidationError("Nilai harus lebih dari 0.")
        return value

    def create(self, validated_data):
        base = convert_to_slug(validated_data['name']) or 'badge'
        code = base

        n = 2
        while Badge.objects.filter(code=code).exists():
            code = f'{base}-{n}'
            n += 1
        return Badge.objects.create(code=code, **validated_data)


class GameProfileSerializer(serializers.ModelSerializer):
    is_staff = serializers.BooleanField(source='user.is_staff', read_only=True)
    user_id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    # level & xp
    level = serializers.SerializerMethodField()

    # streak
    streak = serializers.SerializerMethodField()
    scanned_today = serializers.SerializerMethodField()

    class Meta:
        model = GameProfile
        fields = [
            'is_staff', 'id', 'user_id', 'username',
            'level',
            'streak',
            'last_activity_date', 'scanned_today',
        ]
        read_only_fields = fields

    def get_level(self, obj):
        next = services.next_tier(obj.level)
        xp_prog = services.xp_progress(obj)
        is_max_level = obj.level >= services.MAX_LEVEL
        return {
            'current': obj.level,
            'tier': services.tier_from_level(obj.level),
            'total_xp': obj.total_xp,
            'is_max': is_max_level,
            'next_tier': {
                'level': next[0],
                'name': next[1]
            } if next else None,
            'xp_progress': services.xp_progress(obj),
            'xp_to_next': 0 if is_max_level else xp_prog['needed'] - xp_prog['current']
        }

    def get_streak(self, obj: GameProfile):
        streak = services.effective_streak(obj)
        return {
            'current': obj.current_streak,
            'effective': streak,
            'record': obj.record_streak,
            'next_goal': next((m for m in services.STREAK_MILESTONES if m > streak),
                                services.STREAK_MILESTONES[-1]),
            'freezes': obj.streak_freezes,
            'freeze_week_start': obj.freeze_week_start,
            'freezes_claimed': obj.freezes_claimed_this_week,
            'freezes_claims_remaining': self._claims_remaining(obj),
            'can_claim_freeze': (self._claims_remaining(obj) > 0 
                                 and obj.streak_freezes < services.MAX_STORED_FREEZES),
            'week': services.get_week_summary(obj.user)
        }

    def get_scanned_today(self, obj):
        return obj.last_activity_date == timezone.localdate()

    def _claims_remaining(self, obj):
        today = timezone.localdate()
        week_start = today - timedelta(days=today.weekday())
        claimed = obj.freezes_claimed_this_week if obj.freeze_week_start == week_start else 0
        return max(0, services.MAX_CLAIMS_PER_WEEK - claimed)


class UserBadgeSerializer(serializers.ModelSerializer):
    badge = serializers.SerializerMethodField()

    class Meta:
        model = UserBadge
        fields = ['badge']
        read_only_fields = fields

    def get_badge(self, obj):
        badge = BadgeSerializer(obj.badge).data
        badge['earned_at'] = obj.earned_at.strftime("%d %b %Y")
        badge['earned_at_raw'] = obj.earned_at
        return badge