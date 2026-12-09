from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.views.decorators.csrf import csrf_exempt
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
import json

from scanner.models import FoodLog
from django.db.models import Count, Sum
from django.db.models.functions import TruncDate


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def api_login(request):
    data = request.data if hasattr(request, 'data') else {}
    if not data and request.body:
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            data = {}

    username = data.get('username', '').strip()
    password = data.get('password', '')

    if '@' in username:
        match = User.objects.filter(email__iexact=username).first()
        if match:
            username = match.get_username()

    user = authenticate(request, username=username, password=password)
    if user is not None:
        login(request, user)
        return Response({
            'status': True,
            'message': f'Selamat datang, {user.username}!',
            'username': user.username,
            'user_id': user.id,
        })
    return Response({
        'status': False,
        'message': 'Email/username atau password salah.',
    }, status=status.HTTP_400_BAD_REQUEST)


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def api_register(request):
    data = request.data if hasattr(request, 'data') else {}
    if not data and request.body:
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            data = {}

    username = data.get('username', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    password_confirm = data.get('password_confirm', password)

    if not username or not password:
        return Response({
            'status': False,
            'message': 'Username dan password wajib diisi.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if len(username) < 3 or ' ' in username:
        return Response({
            'status': False,
            'message': 'Username minimal 3 karakter dan tidak boleh mengandung spasi.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if password != password_confirm:
        return Response({
            'status': False,
            'message': 'Konfirmasi password tidak cocok.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if password.lower() == username.lower():
        return Response({
            'status': False,
            'message': 'Password tidak boleh sama dengan username.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if len(password) < 6:
        return Response({
            'status': False,
            'message': 'Password minimal 6 karakter.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if password.isdigit():
        return Response({
            'status': False,
            'message': 'Password tidak boleh hanya berupa angka.',
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        validate_password(password, user=User(username=username, email=email))
    except ValidationError as exc:
        return Response({
            'status': False,
            'message': ' '.join(exc.messages),
        }, status=status.HTTP_400_BAD_REQUEST)

    if User.objects.filter(username__iexact=username).exists():
        return Response({
            'status': False,
            'message': 'Username sudah digunakan.',
        }, status=status.HTTP_400_BAD_REQUEST)

    if email and User.objects.filter(email__iexact=email).exists():
        return Response({
            'status': False,
            'message': 'Email sudah terdaftar.',
        }, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.create_user(username=username, email=email, password=password)
    login(request, user)
    return Response({
        'status': True,
        'message': f'Akun {user.username} berhasil dibuat!',
        'username': user.username,
        'user_id': user.id,
    }, status=status.HTTP_201_CREATED)


@csrf_exempt
@api_view(['POST', 'GET'])
@permission_classes([AllowAny])
def api_logout(request):
    logout(request)
    return Response({
        'status': True,
        'message': 'Logout berhasil!',
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def api_profile(request, username=None):
    if username:
        profile_user = User.objects.filter(username=username).first()
    elif request.user.is_authenticated:
        profile_user = request.user
    else:
        return Response({
            'status': False,
            'message': 'Belum login.',
        }, status=status.HTTP_401_UNAUTHORIZED)

    if not profile_user:
        return Response({
            'status': False,
            'message': 'User tidak ditemukan.',
        }, status=status.HTTP_404_NOT_FOUND)

    logs = FoodLog.objects.filter(user=profile_user)
    stats = logs.aggregate(scans=Count('id'), total_co2=Sum('co2_grams'))
    active_days = (
        logs.annotate(day=TruncDate('scanned_at')).order_by().values('day').distinct().count()
    )

    campus_name = None
    if hasattr(profile_user, 'campus') and profile_user.campus and profile_user.campus.university:
        campus_name = profile_user.campus.university.short_name

    level = 1
    streak = 0
    xp = 0
    if hasattr(profile_user, 'game_profile'):
        gp = profile_user.game_profile
        level = gp.level
        streak = gp.current_streak
        xp = gp.total_xp

    return Response({
        'status': True,
        'username': profile_user.username,
        'email': profile_user.email,
        'campus': campus_name,
        'scan_count': stats['scans'] or 0,
        'total_co2_grams': round(stats['total_co2'] or 0),
        'active_days': active_days,
        'level': level,
        'streak': streak,
        'total_xp': xp,
    })
