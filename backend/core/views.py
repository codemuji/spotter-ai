"""API views. React renders these responses only — no logic duplicated."""

import logging

from django.http import JsonResponse
from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import PlanError
from core.heatmap import build_heatmap, parse_bbox
from core.planner import (
    parse_load_lb,
    plan_trip,
    validate_request,
)

logger = logging.getLogger(__name__)


def health(request):
    return JsonResponse({"status": "ok"})


class PlanView(APIView):
    """POST /api/plan — weather-aware route options per 04-API-CONTRACT."""

    def post(self, request):
        try:
            origin, destination, departure, load_lb, spacing = (
                validate_request(request.data)
            )
            result = plan_trip(
                origin, destination, departure, load_lb, spacing
            )
        except PlanError as exc:
            return Response({"error": exc.message}, status=exc.status)
        except Exception:
            logger.exception("plan request failed")
            return Response(
                {"error": "internal error while planning route"},
                status=500,
            )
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
