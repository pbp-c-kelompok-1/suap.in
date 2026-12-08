from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from datetime import timedelta

from .models import Badge, GameProfile, UserBadge
from .serializers import BadgeSerializer, UserBadgeSerializer, GameProfileSerializer
from .services import get_profile, effective_streak, xp_progress, TIERS, MAX_LEVEL
from scanner.models import CarbonBudget, FoodLog
from scanner.services import calculate_carbon_analogy, get_carbon_status


@api_view(['GET', 'POST'])
@permission_classes([AllowAny])
def api_badges(request):
    if request.method == 'POST':
        # Tambah lencana (khusus staff), dipakai oleh form "Kelola lencana" di Flutter.
        if not request.user.is_authenticated:
            return Response({'detail': 'Authentication required'}, status=401)
        if not request.user.is_staff:
            return Response({'detail': 'Khusus admin'}, status=403)

        data = request.data
        name = str(data.get('name', '')).strip()
        try:
            threshold = int(data.get('threshold'))
        except (TypeError, ValueError):
            threshold = 0
        criteria = data.get('criteriaType') or data.get('criteria_type') or 'scan_amount'
        if not name or threshold < 1 or criteria not in dict(Badge.CRITERIA_TYPES):
            return Response({'detail': 'Data lencana tidak valid'}, status=400)

        code = slugify(name)
        if Badge.objects.filter(code=code).exists():
            return Response({'detail': 'Lencana dengan nama ini sudah ada'}, status=400)
        badge = Badge.objects.create(
            code=code,
            name=name,
            description=str(data.get('description', '')).strip(),
            icon=str(data.get('icon', '')),
            criteria_type=criteria,
            threshold=threshold,
        )
        return Response(BadgeSerializer(badge).data, status=201)

    badges = Badge.objects.all()
    serializer = BadgeSerializer(badges, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([AllowAny])
def api_badge_delete(request, code):
    # Dipakai Flutter: CookieRequest hanya punya get/post, jadi hapus lewat POST.
    if not request.user.is_authenticated:
        return Response({'detail': 'Authentication required'}, status=401)
    if not request.user.is_staff:
        return Response({'detail': 'Khusus admin'}, status=403)
    badge = get_object_or_404(Badge, code=code)
    badge.delete()
    return Response({'success': True, 'message': 'Lencana berhasil dihapus.'})


@api_view(['GET'])
@permission_classes([AllowAny])
def api_user_badges(request):
    if request.user.is_authenticated:
        user_badges = UserBadge.objects.filter(user=request.user)
    else:
        first_user = User.objects.filter(user_badges__isnull=False).first() or User.objects.first()
        if first_user:
            user_badges = UserBadge.objects.filter(user=first_user)
        else:
            user_badges = UserBadge.objects.none()

    serializer = UserBadgeSerializer(user_badges, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_game_profile(request):
    if request.user.is_authenticated:
        profile = get_profile(request.user)
    else:
        first_user = User.objects.first()
        if first_user:
            profile = get_profile(first_user)
        else:
            return Response({
                'username': 'Guest',
                'level': 1,
                'total_xp': 0,
                'current_streak': 0,
                'record_streak': 0,
                'streak_freezes': 0,
                'tier_name': 'Pemula Sadar',
                'xp_percentage': 0,
                'xp_current': 0,
                'xp_needed': 100,
            })

    serializer = GameProfileSerializer(profile)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_dashboard(request):
    today = timezone.localdate()
    target_user = request.user if request.user.is_authenticated else User.objects.first()

    if target_user:
        budget = CarbonBudget.objects.filter(user=target_user, date=today).first()
        used = budget.used_grams if budget else 0.0
        limit = budget.budget_grams if budget else 2000.0
        status_color, status_label = get_carbon_status(used, limit)
        profile = get_profile(target_user)
        prog = xp_progress(profile)
        streak = effective_streak(profile, today)
        badges_count = UserBadge.objects.filter(user=target_user).count()

        tier_name = [name for min_lvl, name in TIERS if profile.level >= min_lvl][-1]

        return Response({
            'status': True,
            'user': {
                'id': target_user.id,
                'username': target_user.username,
            },
            'carbon': {
                'used_grams': used,
                'limit_grams': limit,
                'remaining_grams': max(0.0, limit - used),
                'percent': min(100, round(used / limit * 100)) if limit else 0,
                'status_color': status_color,
                'status_label': status_label,
                'analogy': calculate_carbon_analogy(used),
            },
            'gamification': {
                'level': profile.level,
                'tier_name': tier_name,
                'total_xp': profile.total_xp,
                'xp_current': prog.get('current', 0),
                'xp_needed': prog.get('needed', 100),
                'xp_percent': prog.get('percent', 0),
                'streak': streak,
                'record_streak': profile.record_streak,
                'streak_freezes': profile.streak_freezes,
                'badges_count': badges_count,
            }
        })

    return Response({
        'status': True,
        'user': {'id': 0, 'username': 'Tamu'},
        'carbon': {
            'used_grams': 0,
            'limit_grams': 2000,
            'remaining_grams': 2000,
            'percent': 0,
            'status_color': 'green',
            'status_label': 'Aman',
            'analogy': 'Belum ada scan hari ini',
        },
        'gamification': {
            'level': 1,
            'tier_name': 'Pemula Sadar',
            'total_xp': 0,
            'xp_current': 0,
            'xp_needed': 100,
            'xp_percent': 0,
            'streak': 0,
            'record_streak': 0,
            'streak_freezes': 0,
            'badges_count': 0,
        }
    })
