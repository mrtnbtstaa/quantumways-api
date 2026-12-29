from django.db import models
from django.db.models import Q
from quantumways.models import TimestampModel
from quantumways.utils import next_sequential_number
import uuid

class PurchaseOrder(TimestampModel):

    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    po_control_no = models.CharField(max_length=30, null=True, blank=True)
    document_revisions = models.CharField(max_length=100, null=True)
    pr_no = models.CharField(max_length=30)
    cash_payment = models.BooleanField(default=False, null=True, blank=True)
    cheque_payment = models.BooleanField(default=False, null=True, blank=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    po_date = models.DateField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["po_control_no"], name="unique_purchaseorder_po_control_no"),
            models.UniqueConstraint(fields=["pr_no"], name="unique_purchaseorder_pr_no"),
            models.CheckConstraint(condition=Q(total_amount__gte=0), name="check_purchaseorder_total_amount_nonnegative"),
        ]

    def __str__(self):
        return f"Purchase number: {self.pr_no}" if self.po_control_no in (None, "") else f"Purchase control number: {self.po_control_no}"
    
    def save(self, *args, **kwargs):
        # Only save the latest control no if self control no is None
        if self.po_control_no in (None, ""):
            # Always prefix with "F-00" + number (F-001, F-0010)
            self.po_control_no = f"F-00{next_sequential_number(PurchaseOrder, 'po_control_no', strip_prefix='F-')}"

        super().save(*args, **kwargs)

class PurchaseVendee(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    purchase_order = models.OneToOneField(to=PurchaseOrder, on_delete=models.CASCADE, related_name='vendee')
    company_name = models.CharField(max_length=100)
    address = models.CharField(max_length=100)
    contact_person = models.CharField(max_length=100)
    phone_email = models.CharField(max_length=100)

    def __str__(self):
        return self.company_name

class PurchaseProject(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    purchase_order = models.OneToOneField(to=PurchaseOrder, on_delete=models.CASCADE, related_name='project')
    project_name = models.CharField(max_length=100)
    address = models.CharField(max_length=100)
    contact_person = models.CharField(max_length=100)
    phone_email = models.CharField(max_length=100)

    def __str__(self):
        return self.project_name

class PurchaseAdditionalInformation(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    purchase_order = models.OneToOneField(to=PurchaseOrder, on_delete=models.CASCADE, related_name='additional_information')
    for_delivery = models.BooleanField(default=False, null=True, blank=True)
    for_pick_up_by = models.BooleanField(default=False, null=True, blank=True)
    for_pick_up_by_text = models.CharField(max_length=100, null=True, blank=True)
    remarks = models.TextField(null=True, blank=True)

    def __str__(self):
        return f"Purchase number: {self.purchase_order.pr_no}" if self.purchase_order.po_control_no in (None, "") else f"Purchase control number: {self.purchase_order.po_control_no}"

class PurchaseItem(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(to=PurchaseOrder, on_delete=models.CASCADE, related_name='items')
    quantity = models.IntegerField()
    description = models.TextField(max_length=255)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    unit = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gte=1) & Q(unit_price__gte=0) & Q(amount__gte=0),
                name="check_purchaseorder_item_amounts_positive",
            ),
        ]

    def __str__(self):
        return f"Purchase number: {self.purchase_order.pr_no}" if self.purchase_order.po_control_no in (None, "") else f"Purchase control number: {self.purchase_order.po_control_no}"





