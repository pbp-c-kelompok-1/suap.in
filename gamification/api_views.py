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
from .services import get_profile, effective_streak, xp_progress, check_badges, TIERS, MAX_LEVEL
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
    if not request.user.is_authenticated:
        return Response({'detail': 'Authentication required'}, status=401)
    
    check_badges(request.user)

    unlocked = UserBadge.objects.filter(user=request.user).select_related('badge', 'user')
    locked = Badge.objects.exclude(id__in=unlocked.values_list('badge_id', flat=True))

    criteria = request.query_params.get('criteria_type')
    if criteria:
        unlocked = unlocked.filter(badge__criteria_type=criteria)
        locked = locked.filter(criteria_type=criteria)

    unlocked_data = UserBadgeSerializer(unlocked, many=True).data
    locked_data = BadgeSerializer(locked, many=True).data

    return Response({
        'unlocked': unlocked_data,
        'locked': locked_data,
        'owned_count': len(unlocked_data),
        'total_count': len(unlocked_data) + len(locked_data),
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def api_game_profile(request):
    if not request.user.is_authenticated:
        return Response({'detail': 'Authentication required'}, status=401)
    profile = get_profile(request.user)
    serializer = GameProfileSerializer(profile)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_dashboard(request):
    if not request.user.is_authenticated:
        return Response({'status': False, 'message': 'Authentication required'}, status=401)
    today = timezone.localdate()
    target_user = request.user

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