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
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.middleware.csrf import get_token

from .forms import FriendChallengeForm
from .challenge_services import (
    accept_challenge,
    refresh_challenge,
)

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



def _challenge_payload(challenge, scores, user, error=''):
    return {
        'id': str(challenge.pk),
        'challenger': challenge.challenger.username,
        'opponent': challenge.opponent.username,
        'metric': challenge.metric,
        'duration_days': challenge.duration_days,
        'status': challenge.status,
        'winner': (
            challenge.winner.username
            if challenge.winner else None
        ),
        'created_at': challenge.created_at,
        'started_at': challenge.started_at,
        'ends_at': challenge.ends_at,
        'finished_at': challenge.finished_at,
        'result_snapshot': challenge.result_snapshot or {},
        'scores': scores,
        'error': error,
        'can_accept': (
            challenge.status == 'pending'
            and challenge.opponent_id == user.pk
        ),
        'can_cancel': (
            challenge.status == 'pending'
            and challenge.challenger_id == user.pk
        ),
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_friend_challenges(request):
    user = request.user

    challenges = FriendChallenge.objects.filter(
        Q(challenger=user) | Q(opponent=user)
    ).order_by('-created_at')

    items = []

    for challenge in challenges:
        try:
            challenge, scores = refresh_challenge(
                user, challenge.pk
            )
            items.append(
                _challenge_payload(challenge, scores, user)
            )

        except ValidationError as exc:
            items.append(
                _challenge_payload(
                    challenge,
                    None,
                    user,
                    ' '.join(exc.messages),
                )
            )

        except FriendChallenge.DoesNotExist:
            continue

    form = FriendChallengeForm(user=user)

    opponents = list(
        form.fields['opponent'].queryset.values(
            'id', 'username'
        )
    )

    return Response({
        'username': user.username,
        'challenges': items,
        'opponents': opponents,
        'csrf_token': get_token(request._request),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_create_challenge(request):
    form = FriendChallengeForm(
        request.data,
        user=request.user,
    )

    if not form.is_valid():
        message = ' '.join(
            str(error)
            for errors in form.errors.values()
            for error in errors
        )

        return Response({
            'ok': False,
            'message': message,
        }, status=400)

    challenge = form.save(commit=False)
    challenge.challenger = request.user
    challenge.save()

    return Response({
        'ok': True,
        'message': (
            f'Tantangan dikirim ke '
            f'{challenge.opponent.username}!'
        ),
        'id': str(challenge.pk),
    }, status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_accept_challenge(request, pk):
    try:
        accept_challenge(request.user, pk)

    except FriendChallenge.DoesNotExist:
        return Response({
            'ok': False,
            'message': 'Tantangan tidak ditemukan.',
        }, status=404)

    except PermissionDenied as exc:
        return Response({
            'ok': False,
            'message': str(exc),
        }, status=403)

    except ValidationError as exc:
        return Response({
            'ok': False,
            'message': ' '.join(exc.messages),
        }, status=400)

    return Response({
        'ok': True,
        'message': (
            'Tantangan diterima. '
            'Waktu main dimulai sekarang!'
        ),
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_cancel_challenge(request, pk):
    with transaction.atomic():
        challenge = FriendChallenge.objects.select_for_update().filter(
            pk=pk,
            challenger=request.user,
            status='pending',
        ).first()

        if challenge is None:
            return Response({
                'ok': False,
                'message': 'Tantangan tidak dapat dibatalkan.',
            }, status=404)

        challenge.delete()

    return Response({
        'ok': True,
        'message': 'Tantangan dibatalkan.',
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_refresh_challenge(request, pk):
    try:
        challenge, scores = refresh_challenge(
            request.user, pk
        )

    except FriendChallenge.DoesNotExist:
        return Response({
            'ok': False,
            'message': 'Tantangan tidak ditemukan.',
        }, status=404)

    except PermissionDenied as exc:
        return Response({
            'ok': False,
            'message': str(exc),
        }, status=403)

    except ValidationError as exc:
        return Response({
            'ok': False,
            'message': ' '.join(exc.messages),
        }, status=400)

    return Response({
        'ok': True,
        'message': 'Progres terbaru berhasil dimuat.',
        'challenge': _challenge_payload(
            challenge, scores, request.user
        ),
    })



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

