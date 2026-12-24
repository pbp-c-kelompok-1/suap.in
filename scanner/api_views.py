import base64
import io
import json
import math
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt

from .models import FoodItem, FoodLog, CarbonBudget
from .serializers import FoodItemSerializer, FoodLogSerializer, CarbonBudgetSerializer
from .services import (
    find_food_item,
    calculate_carbon_analogy,
    compress_for_scan,
    detect_food_from_image,
    get_carbon_status,
    match_food_items_to_db,
)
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
    if not request.user.is_authenticated:
        return Response([])
    logs = FoodLog.objects.filter(user=request.user).order_by('-scanned_at')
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
def api_scan_image(request):
    photo_file = request.FILES.get('photo')
    content_type = 'image/jpeg'

    if photo_file is not None:
        content_type = photo_file.content_type or 'image/jpeg'
        image_stream = photo_file
    else:
        data = request.data if hasattr(request, 'data') else {}
        if not data and request.body:
            try:
                data = json.loads(request.body.decode('utf-8'))
            except Exception:
                data = {}

        b64_raw = (data.get('image_base64') or '').strip()
        if not b64_raw:
            return Response({
                'status': False,
                'message': 'Foto makanan wajib dikirim (field photo atau image_base64).'
            }, status=status.HTTP_400_BAD_REQUEST)

        if b64_raw.startswith('data:') and ',' in b64_raw:
            header, b64_raw = b64_raw.split(',', 1)
            if ';' in header:
                content_type = header.split(':', 1)[1].split(';', 1)[0] or 'image/jpeg'

        try:
            raw_bytes = base64.b64decode(b64_raw)
        except Exception:
            return Response({
                'status': False,
                'message': 'Format gambar base64 tidak valid.'
            }, status=status.HTTP_400_BAD_REQUEST)

        image_stream = io.BytesIO(raw_bytes)

    # Sama seperti alur web: kecilkan dulu supaya foto 5 MB dari HP tidak
    # ditahan utuh di memori container.
    compressed, content_type = compress_for_scan(image_stream)
    result, raw_response = detect_food_from_image(io.BytesIO(compressed), content_type)
    if not isinstance(result, dict) or 'detected_items' not in result:
        return Response({
            'status': False,
            'message': 'Gagal mendeteksi makanan dari foto. Coba foto yang lebih jelas.',
            'raw': str(raw_response)[:300],
        }, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

    detected_items = result.get('detected_items', [])
    matched_items = match_food_items_to_db(detected_items)

    formatted_items = []
    for match in matched_items:
        det = match['detected']
        try:
            co2 = round(float(det.get('co2_grams') or 0))
        except (TypeError, ValueError):
            co2 = 0
        formatted_items.append({
            'name': str(det.get('name', '')).strip() or 'Makanan',
            'name_en': det.get('name_en', ''),
            'co2_grams': co2,
            'confidence': det.get('confidence', 'medium'),
            'serving_description': det.get('serving_description', ''),
            'category': det.get('category', ''),
            'analogy': calculate_carbon_analogy(co2),
        })

    total_co2 = sum(item['co2_grams'] for item in formatted_items)
    status_color, status_label = get_carbon_status(total_co2)

    return Response({
        'status': True,
        'detected_items': formatted_items,
        'total_co2_grams': total_co2,
        'analogy': calculate_carbon_analogy(total_co2),
        'status_color': status_color,
        'status_label': status_label,
        'xp_earned': 10 + len(formatted_items),
        'meal_type': result.get('meal_type', ''),
        'notes': result.get('notes', ''),
        'alternative_suggestion': result.get('alternative_suggestion', ''),
        'raw_response': raw_response if isinstance(raw_response, str) else '',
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

    if not request.user.is_authenticated:
        return Response({
            'status': False,
            'message': 'Silakan login terlebih dahulu.'
        }, status=status.HTTP_401_UNAUTHORIZED)

    raw_response = str(data.get('raw_response') or '')
    notes = str(data.get('notes') or '')

    items_payload = data.get('items')
    items = []
    if isinstance(items_payload, list) and items_payload:
        for raw in items_payload:
            if not isinstance(raw, dict):
                continue
            item_name = str(raw.get('name') or raw.get('food_name') or '').strip()[:200]
            try:
                item_co2 = float(raw.get('co2_grams') or raw.get('co2') or 0)
            except (ValueError, TypeError):
                item_co2 = -1.0
            if item_name and 0 < item_co2 <= 50000:
                items.append({'name': item_name, 'co2_grams': item_co2})
    else:
        name = str(data.get('name') or data.get('food_name') or '').strip()[:200]
        try:
            co2 = float(data.get('co2_grams') if data.get('co2_grams') is not None else data.get('co2', 0))
        except (ValueError, TypeError):
            co2 = -1.0
        if name and 0 < co2 <= 50000:
            items.append({'name': name, 'co2_grams': co2})

    if not items:
        return Response({
            'status': False,
            'message': 'Nama makanan dan nilai emisi CO2 (1-50.000 g) wajib valid.'
        }, status=status.HTTP_400_BAD_REQUEST)

    user = request.user

    created_logs = []
    total_co2 = 0.0
    for item in items:
        food_item = find_food_item(item['name'])
        log = FoodLog.objects.create(
            user=user,
            food_item=food_item,
            custom_name=item['name'],
            co2_grams=item['co2_grams'],
            ai_raw_response=raw_response,
            notes=notes,
        )
        created_logs.append(log)
        total_co2 += item['co2_grams']

    budget = _get_or_create_budget(user)
    budget.used_grams += total_co2
    budget.save()

    xp_gained = 10 + len(created_logs)
    try:
        record_scan(user, xp=xp_gained)
    except Exception:
        pass

    first_log = created_logs[0]
    analogy = calculate_carbon_analogy(total_co2)

    return Response({
        'status': True,
        'message': f'{len(created_logs)} item makanan berhasil disimpan ke log!',
        'xp_earned': xp_gained,
        'log': {
            'id': first_log.id,
            'food_name': first_log.custom_name,
            'co2_grams': total_co2,
            'analogy': analogy,
            'scanned_at': first_log.scanned_at.isoformat(),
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
    if not request.user.is_authenticated:
        return Response({
            'status': False,
            'message': 'Silakan login terlebih dahulu.'
        }, status=status.HTTP_401_UNAUTHORIZED)
    try:
        log = FoodLog.objects.get(id=log_id, user=request.user)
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


@csrf_exempt
@api_view(['POST'])
@permission_classes([AllowAny])
def api_update_log(request, log_id):
    if not request.user.is_authenticated:
        return Response({
            'status': False,
            'message': 'Silakan login terlebih dahulu.'
        }, status=status.HTTP_401_UNAUTHORIZED)

    try:
        name = str(request.data.get('name') or '').strip()
        co2_grams = float(request.data.get('co2_grams'))
        notes = str(request.data.get('notes') or '').strip()
    except (TypeError, ValueError):
        return Response({
            'status': False,
            'message': 'Nama makanan dan emisi CO₂ harus diisi dengan benar.'
        }, status=status.HTTP_400_BAD_REQUEST)

    if not name or len(name) > 200:
        return Response({
            'status': False,
            'message': 'Nama makanan wajib diisi (maksimal 200 karakter).'
        }, status=status.HTTP_400_BAD_REQUEST)
    if not math.isfinite(co2_grams) or not 1 <= co2_grams <= 50000:
        return Response({
            'status': False,
            'message': 'Emisi CO₂ harus di antara 1 dan 50.000 gram.'
        }, status=status.HTTP_400_BAD_REQUEST)
    if len(notes) > 2000:
        return Response({
            'status': False,
            'message': 'Catatan maksimal 2.000 karakter.'
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            log = FoodLog.objects.select_for_update().get(
                id=log_id,
                user=request.user,
            )
            previous_co2 = log.co2_grams
            log.custom_name = name
            log.food_item = find_food_item(name)
            log.co2_grams = co2_grams
            log.notes = notes
            log.save(update_fields=['custom_name', 'food_item', 'co2_grams', 'notes'])

            log_date = timezone.localdate(log.scanned_at)
            today = timezone.localdate()
            budget = CarbonBudget.objects.filter(
                user=request.user,
                date=log_date,
            ).first()
            if budget is None and log_date == today:
                budget = _get_or_create_budget(request.user)
            if budget is not None:
                budget.used_grams = max(
                    0.0,
                    budget.used_grams + co2_grams - previous_co2,
                )
                budget.save(update_fields=['used_grams'])
    except FoodLog.DoesNotExist:
        return Response({
            'status': False,
            'message': 'Log makanan tidak ditemukan.'
        }, status=status.HTTP_404_NOT_FOUND)

    response_data = {
        'status': True,
        'message': 'Log makanan berhasil diperbarui.',
        'log': FoodLogSerializer(log).data,
    }
    if budget is not None:
        response_data['budget'] = {
            'used_grams': budget.used_grams,
            'remaining_grams': budget.remaining_grams,
            'budget_grams': budget.budget_grams,
        }
    return Response(response_data)
