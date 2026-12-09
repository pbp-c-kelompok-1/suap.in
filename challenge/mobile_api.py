"""Endpoint JSON untuk aplikasi Flutter (modul challenge).

Halaman web challenge menempelkan datanya langsung ke HTML (json_script), jadi
sebelumnya belum ada endpoint JSON yang memuat SEMUA data Misi, Laporan,
Notifikasi, dan Profil sekaligus. File ini menambahkannya.

Catatan CSRF: aplikasi Flutter (pbp_django_auth) mengirim cookie sessionid tetapi
tidak mengirim X-CSRFToken. Karena itu endpoint tulis untuk mobile dipasang lewat
csrf_exempt di urls.py (lihat bagian "m/..."). Tetap aman karena butuh login.
"""
from datetime import timedelta
import logging

from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from scanner.models import CarbonBudget

from .reports import build_report_history
from .services import (
    DEFAULT_BUDGET_GRAMS,
    build_challenge_data,
    week_totals_by_day,
)
from .views import (
    DAYS_IN_YEAR,
    KG_PER_TREE_PER_YEAR,
    MIN_DAYS_FOR_GOOD_PROJECTION,
    _claimed_today,
)

logger = logging.getLogger(__name__)


def build_report_payload(user):
    """Versi JSON dari perhitungan di challenge_list_view (Laporan minggu ini)."""
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    prev_start = week_start - timedelta(days=7)
    prev_end = week_start - timedelta(days=1)

    this_by_day = week_totals_by_day(user, week_start, today)
    prev_by_day = week_totals_by_day(user, prev_start, prev_end)

    this_g = sum(this_by_day.values())
    prev_g = sum(prev_by_day.values())
    days_logged = len(this_by_day)
    prev_days = len(prev_by_day)
    has_this = days_logged > 0
    has_prev = prev_days > 0

    this_avg = this_g / days_logged if has_this else 0
    prev_avg = prev_g / prev_days if has_prev else 0

    delta_percent = None
    if has_this and has_prev and prev_avg > 0:
        delta_percent = round((this_avg - prev_avg) / prev_avg * 100)

    budget_row = CarbonBudget.objects.filter(user=user, date=today).first()
    budget_day_g = budget_row.budget_grams if budget_row else DEFAULT_BUDGET_GRAMS

    projection = None
    if has_this:
        projection_kg = round(this_avg / 1000 * DAYS_IN_YEAR)
        budget_year_kg = round(budget_day_g / 1000 * DAYS_IN_YEAR)
        bar_max = max(projection_kg, budget_year_kg, 1)
        projection = {
            'kg': projection_kg,
            'daily_avg_kg': round(this_avg / 1000, 1),
            'days_logged': days_logged,
            'budget_day_kg': round(budget_day_g / 1000, 1),
            'budget_year_kg': budget_year_kg,
            'bar_mine': round(projection_kg / bar_max * 100),
            'bar_budget': round(budget_year_kg / bar_max * 100),
            'is_over_budget': projection_kg > budget_year_kg,
            'gap_kg': abs(budget_year_kg - projection_kg),
            'gap_percent': (
                round(abs(budget_year_kg - projection_kg) / budget_year_kg * 100)
                if budget_year_kg else 0
            ),
            'low_confidence': days_logged < MIN_DAYS_FOR_GOOD_PROJECTION,
        }

    savings_kg = savings_trees = is_saving = None
    if has_this and has_prev:
        diff = prev_avg - this_avg
        is_saving = diff > 0
        savings_kg = round(abs(diff) / 1000 * DAYS_IN_YEAR)
        savings_trees = round(savings_kg / KG_PER_TREE_PER_YEAR)

    return {
        'week_start': week_start,
        'week_end': week_end,
        'this_week_kg': round(this_g / 1000, 2),
        'prev_week_kg': round(prev_g / 1000, 2),
        'has_prev_week_data': has_prev,
        'delta_percent': delta_percent,
        'projection': projection,
        'savings_kg': savings_kg,
        'savings_trees': savings_trees,
        'is_saving': is_saving,
        # date -> ISO string ditangani JsonResponse (DjangoJSONEncoder)
        'history': build_report_history(user, today),
    }


@require_GET
def mobile_data(request):
    """Semua data halaman Misi, Laporan, Notifikasi, dan Profil dalam satu JSON."""
    if not request.user.is_authenticated:
        return JsonResponse({'ok': False, 'message': 'Belum login.'}, status=401)

    stage = 'misi'
    try:
        data = build_challenge_data(request.user, claimed_today=_claimed_today(request))
        stage = 'laporan'
        data['report'] = build_report_payload(request.user)
    except Exception as exc:
        logger.exception('Mobile challenge data failed during %s (user_id=%s)', stage, request.user.pk)
        return JsonResponse(
            {'ok': False, 'message': f'Data {stage} gagal disiapkan: {type(exc).__name__}: {exc}'},
            status=500,
        )
    return JsonResponse({'ok': True, **data})
