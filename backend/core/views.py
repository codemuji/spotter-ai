"""API views. React renders these responses only — no logic duplicated."""

import logging
from datetime import datetime, timezone

from django.core.cache import cache
from django.http import JsonResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import PlanError
from core.heatmap import build_heatmap, parse_bbox
from core.net import cache_key_for
from core.planner import (
    parse_load_lb,
    plan_trip,
    validate_request,
)

logger = logging.getLogger(__name__)

# Last-good plan per request params, served (flagged stale) when an
# upstream provider is down — keeps the demo working through outages.
PLAN_STALE_TTL = 6 * 3600


def health(request):
    return JsonResponse({"status": "ok"})


def _plan_key(origin, destination, departure, load_lb, spacing):
    raw = "|".join(
        [
            origin.strip().lower(),
            destination.strip().lower(),
            departure.isoformat(),
            f"{load_lb}",
            f"{spacing}",
        ]
    )
    return cache_key_for("plan:" + raw)


def _stale_plan(key):
    stale = cache.get(key)
    if stale is None:
        return None
    return {
        **stale,
        "stale": True,
        "stale_note": (
            "live weather/routing unavailable — showing the last "
            "cached plan for this request"
        ),
    }


class PlanView(APIView):
    """POST /api/plan — weather-aware route options per 04-API-CONTRACT."""

    def post(self, request):
        try:
            origin, destination, departure, load_lb, spacing = (
                validate_request(request.data)
            )
        except PlanError as exc:
            return Response({"error": exc.message}, status=exc.status)

        key = _plan_key(origin, destination, departure, load_lb, spacing)
        try:
            result = plan_trip(
                origin, destination, departure, load_lb, spacing
            )
        except PlanError as exc:
            if exc.status >= 500:
                stale = _stale_plan(key)
                if stale is not None:
                    return Response(stale)
            return Response({"error": exc.message}, status=exc.status)
        except Exception:
            logger.exception("plan request failed")
            stale = _stale_plan(key)
            if stale is not None:
                return Response(stale)
            return Response(
                {"error": "internal error while planning route"},
                status=500,
            )

        result["generated_at"] = datetime.now(timezone.utc).isoformat()
        cache.set(key, result, PLAN_STALE_TTL)
        return Response(result)


class HeatmapView(APIView):
    """GET /api/heatmap?bbox=minLon,minLat,maxLon,maxLat&load_lb=."""

    def get(self, request):
        try:
            bbox = parse_bbox(request.query_params.get("bbox"))
            load_lb = parse_load_lb(
                request.query_params.get("load_lb", 0)
            )
            result = build_heatmap(bbox, load_lb)
        except PlanError as exc:
            return Response({"error": exc.message}, status=exc.status)
        except Exception:
            logger.exception("heatmap request failed")
            return Response(
                {"error": "internal error while building heatmap"},
                status=500,
            )
        return Response(result)
