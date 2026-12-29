from django.db import models
from django.db.models import Q
from quantumways.models import TimestampModel
from quantumways.utils import next_sequential_number
import uuid

class PettyCash(TimestampModel):

    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    control_no = models.CharField(null=True, blank=True)
    document_revisions = models.CharField(max_length=100, null=True)
    pc_given = models.IntegerField()
    date = models.DateField(null=True, blank=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    requested_and_received_by = models.CharField(max_length=100, null=True, blank=True)
    location = models.CharField(max_length=100, null=True, blank=True)
    released_by = models.CharField(max_length=100, null=True, blank=True)
    remarks = models.CharField(max_length=100, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["control_no"], name="unique_pettycash_control_no"),
            models.CheckConstraint(condition=Q(pc_given__gte=0), name="check_pettycash_pc_given_nonnegative"),
        ]

    def __str__(self):
        return (
            str(self.id)
            if self.control_no in (None, "")
            else self.control_no
        )
    
    def save(self, *args, **kwargs):
        # Only save the latest control no if self control no is None
        if self.control_no in (None, ""):
            # Format it to always start with "0000"
            self.control_no = f"0000{next_sequential_number(PettyCash, 'control_no')}"

        return super().save(*args, **kwargs)
    
class PettyItem(TimestampModel):

    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    petty_cash = models.ForeignKey(to=PettyCash, on_delete=models.CASCADE, related_name='items')
    no_of_items = models.IntegerField()
    unit = models.CharField(null=True, blank=True)
    services_purchased = models.CharField(max_length=100, null=True, blank=True)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(no_of_items__gte=0) & Q(unit_cost__gte=0) & Q(amount__gte=0),
                name="check_pettyitem_amounts_nonnegative",
            ),
        ]

    def __str__(self):
        return self.services_purchased
