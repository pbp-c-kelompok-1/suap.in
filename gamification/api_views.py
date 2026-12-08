from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.text import slugify
from datetime import timedelta

from gamification import serializers, services, permissions
from gamification.models import Badge, UserBadge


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
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def user_game_profile(request):
    profile = services.get_profile(request.user)
    return Response(serializers.GameProfileSerializer(profile).data)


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
@permission_classes([IsAuthenticated])
def user_badges_list(request):
    services.check_badges(request.user)

    unlocked = UserBadge.objects.filter(user=request.user).select_related('badge', 'user')
    locked = Badge.objects.exclude(id__in=unlocked.values_list('badge_id', flat=True))

    criteria = request.query_params.get('criteria_type')
    if criteria:
        unlocked = unlocked.filter(badge__criteria_type=criteria)
        locked = locked.filter(criteria_type=criteria)

    unlocked_data = serializers.UserBadgeSerializer(unlocked, many=True).data
    locked_data = serializers.BadgeSerializer(locked, many=True).data

    return Response({
        'unlocked': unlocked_data,
        'locked': locked_data,
        'owned_count': len(unlocked_data),
        'total_count': len(unlocked_data) + len(locked_data),
    })


@api_view(['GET', 'POST'])
@permission_classes([permissions.IsGamificationStaffOrReadOnly])
def badge_list(request):
    if request.method == 'POST':
        serializer = serializers.BadgeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    badges = Badge.objects.all().order_by('criteria_type', 'threshold', 'name')
    
    name_query = request.query_params.get('name', '').strip()
    criteria_query = request.query_params.get('criteria_type', '').strip()
    if name_query:
        badges = badges.filter(name__icontains=name_query)
    if criteria_query:
        badges = badges.filter(criteria_type__icontains=criteria_query)
            
    serializer = serializers.BadgeSerializer(badges, many=True, context={"request": request})
    return Response(serializer.data)


@api_view(['GET', 'HEAD', 'DELETE'])
@permission_classes([permissions.IsGamificationStaffOrReadOnly])
def badge_detail(request, code):
    badge = get_object_or_404(Badge, code=code)
    if request.method in ('GET', 'HEAD'):
        serializer = serializers.BadgeSerializer(badge, context={"request": request})
        return Response(serializer.data)

    badge.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)