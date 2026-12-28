"""API views. React renders these responses only — no logic duplicated."""

import logging

from rest_framework.response import Response
from rest_framework.views import APIView

from core.errors import PlanError
from core.planner import plan_trip, validate_request

logger = logging.getLogger(__name__)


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
