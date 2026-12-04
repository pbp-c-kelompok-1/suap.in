from rest_framework import serializers
from django.contrib.auth.models import User
from .models import University, CampusMembership, Friendship


class UniversitySerializer(serializers.ModelSerializer):
    class Meta:
        model = University
        fields = ['id', 'name', 'short_name', 'city']


class SocialUserSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    campus = serializers.CharField(allow_null=True)


class LeaderboardEntrySerializer(serializers.Serializer):
    pos = serializers.IntegerField()
    username = serializers.CharField()
    campus = serializers.CharField(allow_null=True)
    scans = serializers.IntegerField()
    avg_co2 = serializers.IntegerField()
    total_kg = serializers.FloatField()
    is_me = serializers.BooleanField(default=False)
    gap = serializers.BooleanField(default=False)


class CampusRankSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    short_name = serializers.CharField()
    pos = serializers.IntegerField(allow_null=True)
    avg_co2 = serializers.IntegerField(allow_null=True)
    scans = serializers.IntegerField()
    active_members = serializers.IntegerField()
    member_count = serializers.IntegerField()
    total_kg = serializers.FloatField()


class FriendItemSerializer(serializers.Serializer):
    user = SocialUserSerializer()
    xp = serializers.IntegerField()
    friendship_id = serializers.IntegerField()


class PendingRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    user = SocialUserSerializer()


class SearchResultSerializer(serializers.Serializer):
    user = SocialUserSerializer()
    status = serializers.CharField()
    friendship_id = serializers.IntegerField(allow_null=True)
