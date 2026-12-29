from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import PurchaseItem
from quantumways.services.services import refresh_total
import logging
logger = logging.getLogger(__name__)

@receiver([post_save, post_delete], sender=PurchaseItem)
def update_total_amount(sender, instance, **kwargs):
    # Purchase request model instance
    purchase_order = instance.purchase_order

    refresh_total(purchase_order, 'items', total_field='total_amount')

    logger.info(f"Updated total for PR {purchase_order.po_control_no} = {purchase_order.total_amount}")