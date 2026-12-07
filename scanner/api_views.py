import json
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt

from .models import FoodItem, FoodLog, CarbonBudget
from .serializers import FoodItemSerializer, FoodLogSerializer, CarbonBudgetSerializer
from .services import find_food_item, calculate_carbon_analogy
from gamification.services import record_scan


def _get_or_create_budget(user):
    today = timezone.localdate()
    budget, _ = CarbonBudget.objects.get_or_create(
        user=user,
        date=today,
        defaults={'budget_grams': 2000.0, 'used_grams': 0.0}
    )
    return budget


@api_view(['GET'])
@permission_classes([AllowAny])
def api_food_items(request):
    items = FoodItem.objects.all()
    serializer = FoodItemSerializer(items, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_food_logs(request):
    if request.user.is_authenticated:
        logs = FoodLog.objects.filter(user=request.user).order_by('-scanned_at')
    else:
        logs = FoodLog.objects.all().order_by('-scanned_at')[:20]
    serializer = FoodLogSerializer(logs, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_carbon_budget(request):
    today = timezone.localdate()
    if request.user.is_authenticated:
        budget = _get_or_create_budget(request.user)
        serializer = CarbonBudgetSerializer(budget)
        return Response(serializer.data)
    
    return Response({
        'date': str(today),
        'budget_grams': 2000.0,
        'used_grams': 0.0,
        'remaining_grams': 2000.0,
        'percentage_used': 0.0
    })


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def api_save_log(request):
    data = request.data if hasattr(request, 'data') else {}
    if not data and request.body:
        try:
            data = json.loads(request.body.decode('utf-8'))
        except Exception:
            data = {}

    name = (data.get('name') or data.get('food_name') or 'Makanan').strip()
    try:
        co2 = float(data.get('co2_grams') or data.get('co2') or 500.0)
    except (ValueError, TypeError):
        co2 = 500.0

    notes = data.get('notes', '')

    user = request.user if request.user.is_authenticated else User.objects.first()
    if not user:
        return Response({
            'status': False,
            'message': 'User tidak ditemukan.'
        }, status=status.HTTP_400_BAD_REQUEST)

    food_item = find_food_item(name)
    log = FoodLog.objects.create(
        user=user,
        food_item=food_item,
        custom_name=name,
        co2_grams=co2,
        notes=notes,
    )

    budget = _get_or_create_budget(user)
    budget.used_grams += co2
    budget.save()

    xp_gained = 15
    try:
        record_scan(user, xp=xp_gained)
    except Exception:
        pass

    analogy = calculate_carbon_analogy(co2)

    return Response({
        'status': True,
        'message': f'{name} berhasil disimpan ke log!',
        'log': {
            'id': log.id,
            'food_name': name,
            'co2_grams': co2,
            'analogy': analogy,
            'scanned_at': log.scanned_at.isoformat(),
        },
        'budget': {
            'used_grams': budget.used_grams,
            'remaining_grams': budget.remaining_grams,
            'budget_grams': budget.budget_grams,
        }
    }, status=status.HTTP_201_CREATED)


@csrf_exempt
@api_view(['POST', 'DELETE'])
@permission_classes([AllowAny])
def api_delete_log(request, log_id):
    try:
        if request.user.is_authenticated:
            log = FoodLog.objects.get(id=log_id, user=request.user)
        else:
            log = FoodLog.objects.get(id=log_id)
    except FoodLog.DoesNotExist:
        return Response({
            'status': False,
            'message': 'Log makanan tidak ditemukan.'
        }, status=status.HTTP_404_NOT_FOUND)

    co2_to_reduce = log.co2_grams
    user = log.user
    log.delete()

    budget = _get_or_create_budget(user)
    budget.used_grams = max(0.0, budget.used_grams - co2_to_reduce)
    budget.save()

    return Response({
        'status': True,
        'message': 'Log makanan berhasil dihapus.',
        'budget': {
            'used_grams': budget.used_grams,
            'remaining_grams': budget.remaining_grams,
        }
    })
