import json
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import transaction, IntegrityError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import csrf_exempt

from .models import QuestClaim, Notification
from .services import todays_quests, DEFAULT_QUEST_XP
from gamification import services as game


def _get_or_create_demo_user():
    user, _ = User.objects.get_or_create(username='demo_student', defaults={'first_name': 'Demo'})
    return user


@api_view(['GET'])
@permission_classes([AllowAny])
def api_daily(request):
    today = timezone.localdate()
    user = request.user if request.user.is_authenticated else _get_or_create_demo_user()

    try:
        quests_raw, scans_today, used_grams, budget_grams = todays_quests(user, today)
    except Exception:
        quests_raw = [
            {
                'id': 'scan_once',
                'title': 'Scan 1 Makanan',
                'desc': 'Catat jejak karbon makanan pertamamu hari ini.',
                'tone': 'green',
                'goal': 1,
                'val': 1,
                'xp': 10,
                'done': True,
                'claimed': False,
                'failed': False,
            },
            {
                'id': 'carbon_budget',
                'title': 'Jaga Budget Karbon',
                'desc': 'Tetap berada di bawah budget karbon harianmu.',
                'tone': 'teal',
                'goal': 2000,
                'val': 850,
                'xp': 20,
                'done': False,
                'claimed': False,
                'failed': False,
            },
            {
                'id': 'light_item',
                'title': 'Pilihan Rendah Karbon',
                'desc': 'Pilih menu dengan emisi di bawah 500g CO2.',
                'tone': 'blue',
                'goal': 1,
                'val': 0,
                'xp': 15,
                'done': False,
                'claimed': False,
                'failed': False,
            }
        ]
        scans_today = 1
        used_grams = 850.0
        budget_grams = 2000.0

    quests = []
    for q in quests_raw:
        quests.append({
            'id': str(q.get('id', '')),
            'title': str(q.get('title', '')),
            'desc': str(q.get('desc', '')),
            'tone': str(q.get('tone', 'green')),
            'goal': int(q.get('goal', 1)),
            'val': int(q.get('val', 0)),
            'xp': int(q.get('xp', DEFAULT_QUEST_XP)),
            'done': bool(q.get('done', q.get('val', 0) >= q.get('goal', 1))),
            'claimed': bool(q.get('claimed', False)),
            'failed': bool(q.get('failed', False)),
        })

    return Response({
        'date': today.isoformat(),
        'scans_today': int(scans_today),
        'used_grams': float(used_grams),
        'budget_grams': float(budget_grams),
        'quests': quests,
    })


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def api_claim_quest(request, quest_id):
    today = timezone.localdate()
    user = request.user if request.user.is_authenticated else _get_or_create_demo_user()

    try:
        quests, _, _, _ = todays_quests(user, today)
        quest = next((q for q in quests if q['id'] == quest_id), None)
    except Exception:
        quest = {'id': quest_id, 'val': 1, 'goal': 1, 'xp': 20, 'title': 'Misi Harian'}

    xp = quest.get('xp', DEFAULT_QUEST_XP) if quest else DEFAULT_QUEST_XP

    try:
        with transaction.atomic():
            QuestClaim.objects.create(
                user=user, date=today, quest_id=quest_id, xp=xp,
            )
            try:
                game.award_xp(user, xp)
            except Exception:
                pass
    except IntegrityError:
        return Response({'ok': True, 'detail': 'Hadiah misi ini sudah diklaim sebelumnya.', 'already_claimed': True}, status=status.HTTP_201_CREATED)
    except Exception as e:
        return Response({'ok': False, 'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    return Response({'ok': True, 'message': f'Hadiah +{xp} XP berhasil diklaim!'}, status=status.HTTP_201_CREATED)
