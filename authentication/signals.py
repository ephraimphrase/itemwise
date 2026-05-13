"""
Authentication signals.
"""

import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model

logger = logging.getLogger("itemwise.auth")
User = get_user_model()


@receiver(post_save, sender=User)
def log_user_created(sender, instance, created, **kwargs):
    if created:
        logger.info(
            "New user created: %s (role=%s, shop=%s)",
            instance.email, instance.role,
            instance.shop.name if instance.shop else "none",
        )
