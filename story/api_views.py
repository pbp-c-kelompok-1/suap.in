import json
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.middleware.csrf import get_token
from .rewards import reward_cards, claim_reward
from .models import MilestoneReward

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



def _reward_payload(user):
    profile, cards = reward_cards(user)

    milestones = []

    for card in cards:
        reward = card['reward']

        milestones.append({
            'id': reward.pk if reward else None,
            'code': card['code'],
            'title': card['title'],
            'kind': card['kind'],
            'target': card['target'],
            'xp': card['xp'],
            'status': card['status'],
            'current': card['current'],
            'percent': card['percent'],
            'label': card['label'],
        })

    return {
        'level': profile.level,
        'total_xp': profile.total_xp,
        'available_count': sum(
            card['status'] == 'available'
            for card in cards
        ),
        'claimed_count': sum(
            card['status'] == 'claimed'
            for card in cards
        ),
        'earned_count': sum(
            card['status'] != 'locked'
            for card in cards
        ),
        'milestones': milestones,
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_rewards(request):
    data = _reward_payload(request.user)
    data['csrf_token'] = get_token(request._request)

    return Response(data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_claim_reward(request, pk):
    try:
        reward, claimed = claim_reward(
            request.user,
            pk,
        )

    except MilestoneReward.DoesNotExist:
        return Response({
            'ok': False,
            'message': 'Reward tidak ditemukan.',
        }, status=404)

    data = _reward_payload(request.user)

    data.update({
        'ok': True,
        'claimed': claimed,
        'message': (
            f'Berhasil klaim {reward.xp_amount} XP!'
            if claimed
            else 'Reward sudah pernah diklaim.'
        ),
    })

    data['csrf_token'] = get_token(request._request)

    return Response(data)

