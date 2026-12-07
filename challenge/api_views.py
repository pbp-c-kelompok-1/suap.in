import json

from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from gamification import services as game

from .models import Notification, QuestClaim, WeeklyReport
from .serializers import (
    NotificationSerializer,
    QuestSerializer,
    WeeklyReportSerializer,
)
from .services import DEFAULT_QUEST_XP, todays_quests

# ---------------------------------------------------------------------
# Versi Annisa (feat/challenge): wajib login. Dipakai di /api/challenge/...
# Izin ditulis eksplisit di tiap class supaya tidak bergantung pada
# REST_FRAMEWORK di settings.py (master belum punya blok itu).
# ---------------------------------------------------------------------


class DailyQuestAPIView(APIView):
    """GET /api/challenge/daily/ -> 3 misi harian + progres + status klaim."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.localdate()
        quests, scans_today, used_grams, budget_grams = todays_quests(request.user, today)

        claimed_ids = set(
            QuestClaim.objects.filter(user=request.user, date=today)
            .values_list('quest_id', flat=True)
        )
        for q in quests:
            q['claimed'] = q['id'] in claimed_ids

        return Response({
            'date': today.isoformat(),
            'scans_today': scans_today,
            'used_grams': used_grams,
            'budget_grams': budget_grams,
            'quests': QuestSerializer(quests, many=True).data,
        })


class ClaimQuestAPIView(APIView):
    """POST /api/challenge/daily/<quest_id>/claim/ -> klaim XP misi yang selesai."""
    permission_classes = [IsAuthenticated]

    def post(self, request, quest_id):
        today = timezone.localdate()
        quests, _, _, _ = todays_quests(request.user, today)
        quest = next((q for q in quests if q['id'] == quest_id), None)

        if quest is None:
            return Response({'detail': 'Misi tidak ditemukan.'},
                            status=status.HTTP_404_NOT_FOUND)
        if quest['val'] < quest['goal']:
            return Response({'detail': 'Misi ini belum selesai.'},
                            status=status.HTTP_400_BAD_REQUEST)

        xp = quest.get('xp', DEFAULT_QUEST_XP)
        try:
            with transaction.atomic():
                QuestClaim.objects.create(user=request.user, date=today,
                                          quest_id=quest_id, xp=xp)
                result = game.award_xp(request.user, xp)
        except IntegrityError:
            return Response({'detail': 'Hadiah misi ini sudah diklaim.'},
                            status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'quest_id': quest_id,
            'xp': xp,
            'level': result['level'],
            'leveled_up': result['leveled_up'],
        }, status=status.HTTP_201_CREATED)


class NotificationViewSet(mixins.ListModelMixin,
                          mixins.RetrieveModelMixin,
                          mixins.DestroyModelMixin,
                          viewsets.GenericViewSet):
    """
    GET    /api/challenge/notifications/            daftar notifikasi
    GET    /api/challenge/notifications/<id>/       detail
    DELETE /api/challenge/notifications/<id>/       hapus (soft: dismissed=True)
    POST   /api/challenge/notifications/<id>/read/  tandai dibaca
    POST   /api/challenge/notifications/read-all/   tandai semua dibaca
    """
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user, dismissed=False)

    def perform_destroy(self, instance):
        # Sama seperti di web: barisnya tetap ada supaya tidak muncul lagi.
        instance.dismissed = True
        instance.save(update_fields=['dismissed'])

    @action(detail=True, methods=['post'])
    def read(self, request, pk=None):
        notif = self.get_object()
        if notif.read_at is None:
            notif.read_at = timezone.now()
            notif.save(update_fields=['read_at'])
        return Response(self.get_serializer(notif).data)

    @action(detail=False, methods=['post'], url_path='read-all')
    def read_all(self, request):
        updated = self.get_queryset().filter(read_at__isnull=True).update(read_at=timezone.now())
        return Response({'updated': updated})


class WeeklyReportViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/challenge/reports/ dan /api/challenge/reports/<id>/ (hanya milik sendiri)."""
    serializer_class = WeeklyReportSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return WeeklyReport.objects.filter(user=self.request.user)


# ---------------------------------------------------------------------
# Versi Syahid (master): endpoint demo yang publik. Masih dipakai oleh
# challenge/urls.py (api/daily/, daily/ dan alias-nya), jadi JANGAN dihapus.
# ---------------------------------------------------------------------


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