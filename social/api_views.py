import json
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt

from .models import University, CampusMembership, Friendship
from .friends import (
    FriendshipError, friend_ids, relation_status, remove, respond, send_request
)
from .services import (
    carbon_leaderboard, leaderboard_rows, min_scans, month_start, ranked_campuses
)
from .serializers import UniversitySerializer


def _user_campus(user):
    try:
        return user.campus.university.short_name
    except Exception:
        return None


def _user_xp(user):
    try:
        return user.game_profile.xp
    except Exception:
        return 0


@api_view(['GET'])
@permission_classes([AllowAny])
def api_leaderboard(request):
    tab = request.GET.get('tab', 'national')
    if tab not in ['friends', 'campus', 'national']:
        tab = 'national'

    ranked, mine, reason = carbon_leaderboard(request.user, tab)
    need = min_scans()
    rows = leaderboard_rows(ranked, request.user)

    results = []
    for r in rows:
        results.append({
            'pos': r.get('pos', 0),
            'username': r['user'].username if hasattr(r.get('user'), 'username') else str(r.get('user', '')),
            'campus': _user_campus(r['user']) if hasattr(r.get('user'), 'username') else None,
            'scans': r.get('scans', 0),
            'avg_co2': round(r.get('avg', 0)),
            'total_kg': float(r.get('kg', 0.0)),
            'is_me': bool(r.get('is_me', False)),
            'gap': bool(r.get('gap', False)),
        })

    return Response({
        'tab': tab,
        'min_scans': need,
        'my_scans': mine['scans'] if mine else 0,
        'scans_needed': max(0, need - (mine['scans'] if mine else 0)),
        'reason': reason or '',
        'results': results,
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def api_campus_war(request):
    period_start = month_start().isoformat()
    need = min_scans()
    campuses = ranked_campuses(month_start())

    my_campus_data = None
    if request.user.is_authenticated:
        membership = CampusMembership.objects.filter(user=request.user).select_related('university').first()
        if membership:
            my_campus_data = UniversitySerializer(membership.university).data

    results = []
    for c in campuses:
        results.append({
            'id': c.id,
            'name': c.name,
            'short_name': c.short_name,
            'pos': getattr(c, 'pos', None),
            'avg_co2': getattr(c, 'avg_co2', None),
            'scans': getattr(c, 'scans', 0),
            'active_members': getattr(c, 'active_members', 0),
            'member_count': getattr(c, 'member_count', 0),
            'total_kg': float(getattr(c, 'total_kg', 0.0)),
        })

    return Response({
        'period_start': period_start,
        'min_scans': need,
        'my_campus': my_campus_data,
        'results': results,
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def api_universities(request):
    unis = University.objects.all().order_by('short_name')
    return Response(UniversitySerializer(unis, many=True).data)


@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_choose_campus(request):
    try:
        data = request.data
    except Exception:
        data = json.loads(request.body or '{}')

    uni_id = data.get('university')
    if not uni_id:
        return Response({'ok': False, 'message': 'Pilih universitas terlebih dahulu.'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        uni = University.objects.get(pk=uni_id)
    except University.DoesNotExist:
        return Response({'ok': False, 'message': 'Universitas tidak ditemukan.'}, status=status.HTTP_404_NOT_FOUND)

    membership, created = CampusMembership.objects.get_or_create(user=request.user, defaults={'university': uni})
    if not created:
        membership.university = uni
        membership.save()

    return Response({'ok': True, 'message': f'Kampusmu sekarang {uni.short_name}.'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def api_friends(request):
    user = request.user
    q = request.GET.get('q', '').strip()

    # Daftar teman yang sudah diterima
    friendships = Friendship.objects.filter(
        status=Friendship.ACCEPTED
    ).filter(
        models_q := (models_q_def := (lambda: None)()) or True
    )
    from django.db.models import Q
    friendships = Friendship.objects.filter(
        Q(from_user=user) | Q(to_user=user),
        status=Friendship.ACCEPTED
    ).select_related('from_user__campus__university', 'to_user__campus__university')

    friends_list = []
    for f in friendships:
        other = f.other(user)
        friends_list.append({
            'user': {
                'id': other.id,
                'username': other.username,
                'campus': _user_campus(other),
            },
            'xp': _user_xp(other),
            'friendship_id': f.id,
        })

    # Permintaan masuk
    incoming_list = []
    for f in Friendship.objects.filter(to_user=user, status=Friendship.PENDING).select_related('from_user__campus__university'):
        incoming_list.append({
            'id': f.id,
            'user': {
                'id': f.from_user.id,
                'username': f.from_user.username,
                'campus': _user_campus(f.from_user),
            }
        })

    # Permintaan keluar
    outgoing_list = []
    for f in Friendship.objects.filter(from_user=user, status=Friendship.PENDING).select_related('to_user__campus__university'):
        outgoing_list.append({
            'id': f.id,
            'user': {
                'id': f.to_user.id,
                'username': f.to_user.username,
                'campus': _user_campus(f.to_user),
            }
        })

    # Pencarian user jika ada q
    results_list = []
    if q:
        matched_users = User.objects.filter(username__icontains=q).exclude(pk=user.pk)[:20]
        for u in matched_users:
            st, f = relation_status(user, u)
            results_list.append({
                'user': {
                    'id': u.id,
                    'username': u.username,
                    'campus': _user_campus(u),
                },
                'status': st,
                'friendship_id': f.id if f else None,
            })

    return Response({
        'friends': friends_list,
        'incoming': incoming_list,
        'outgoing': outgoing_list,
        'results': results_list,
    })


@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_friend_request(request):
    try:
        data = request.data
    except Exception:
        data = json.loads(request.body or '{}')

    target_username = data.get('username', '').strip()
    if not target_username:
        return Response({'ok': False, 'message': 'Username tidak boleh kosong.'}, status=status.HTTP_400_BAD_REQUEST)

    try:
        target_user = User.objects.get(username=target_username)
    except User.DoesNotExist:
        return Response({'ok': False, 'message': 'Pengguna tidak ditemukan.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        msg = send_request(request.user, target_user)
        return Response({'ok': True, 'message': msg})
    except FriendshipError as e:
        return Response({'ok': False, 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_friend_respond(request, pk):
    try:
        data = request.data
    except Exception:
        data = json.loads(request.body or '{}')

    action = data.get('action')
    try:
        friendship = Friendship.objects.get(pk=pk)
    except Friendship.DoesNotExist:
        return Response({'ok': False, 'message': 'Permintaan tidak ditemukan.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        msg = respond(friendship, request.user, accept=(action == 'accept'))
        return Response({'ok': True, 'message': msg})
    except FriendshipError as e:
        return Response({'ok': False, 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)


@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def api_friend_delete(request, pk):
    try:
        friendship = Friendship.objects.get(pk=pk)
    except Friendship.DoesNotExist:
        return Response({'ok': False, 'message': 'Pertemanan tidak ditemukan.'}, status=status.HTTP_404_NOT_FOUND)

    try:
        msg = remove(friendship, request.user)
        return Response({'ok': True, 'message': msg})
    except FriendshipError as e:
        return Response({'ok': False, 'message': str(e)}, status=status.HTTP_400_BAD_REQUEST)
