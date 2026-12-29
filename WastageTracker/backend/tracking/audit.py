"""Structured audit events, emitted after committed DB mutations. Retain logs securely."""
import logging
import json
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger("tracking.audit")
def audit(user, action, kind, pk):
    payload = {"time": timezone.now().isoformat(), "shop_id": user.shop_id, "actor_id": user.pk,
               "action": action, "object": kind, "object_id": str(pk)}
    transaction.on_commit(lambda: logger.info(json.dumps(payload, separators=(",", ":"))))
