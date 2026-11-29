"""Health check endpoints used by Kubernetes probes."""

from fastapi import APIRouter, Request, Response

router = APIRouter(prefix="/health", tags=["health"])


# Liveness: "is the process alive?" If this fails, Kubernetes restarts the pod.
@router.get("/live")
def live():
    return {"status": "alive"}


# Readiness: "can this pod serve predictions?" It is only ready once the model
# has loaded. Until then, Kubernetes does not send it any traffic.
@router.get("/ready")
def ready(request: Request, response: Response):
    if getattr(request.app.state, "predictor", None) is None:
        response.status_code = 503
        return {"status": "not ready", "reason": "model not loaded"}
    return {"status": "ready"}
