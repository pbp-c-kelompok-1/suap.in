import json
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt

from .models import StoryComic, StoryPage, FriendChallenge, MilestoneReward
from .serializers import (
    StoryComicSerializer, StoryPageSerializer, FriendChallengeSerializer, MilestoneRewardSerializer
)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_comics(request):
    comics = StoryComic.objects.filter(is_published=True).order_by('bab')
    serializer = StoryComicSerializer(comics, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_comic_detail(request, bab):
    comic = get_object_or_404(StoryComic, bab=bab, is_published=True)
    serializer = StoryComicSerializer(comic, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_friend_challenges(request):
    if not request.user.is_authenticated:
        return Response([])

    from django.db.models import Q
    challenges = FriendChallenge.objects.filter(
        Q(challenger=request.user) | Q(opponent=request.user)
    ).order_by('-created_at')
    serializer = FriendChallengeSerializer(challenges, many=True)
    return Response(serializer.data)


@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_create_challenge(request):
    try:
        data = request.data
    except Exception:
        data = json.loads(request.body or '{}')

    opponent_username = data.get('opponent')
    metric = data.get('metric', 'lowest_co2')
    duration = int(data.get('duration_days', 7))

    try:
        opponent = User.objects.get(username=opponent_username)
    except User.DoesNotExist:
        return Response({'ok': False, 'message': 'Lawan tidak ditemukan.'}, status=status.HTTP_404_NOT_FOUND)

    if opponent == request.user:
        return Response({'ok': False, 'message': 'Tidak bisa menantang diri sendiri.'}, status=status.HTTP_400_BAD_REQUEST)

    ch = FriendChallenge.objects.create(
        challenger=request.user,
        opponent=opponent,
        metric=metric,
        duration_days=duration,
        status='pending'
    )
    return Response({'ok': True, 'message': f'Tantangan dikirim ke {opponent.username}!', 'id': str(ch.id)}, status=status.HTTP_201_CREATED)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_rewards(request):
    if not request.user.is_authenticated:
        return Response([])
    rewards = MilestoneReward.objects.filter(user=request.user)
    return Response(MilestoneRewardSerializer(rewards, many=True).data)
