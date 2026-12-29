from django.db import models
from django.db.models import Q
from quantumways.models import TimestampModel
from quantumways.utils import next_sequential_number
import uuid

class VoucherLiquidation(TimestampModel):

    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    voucher_no = models.CharField(max_length=30, null=True, blank=True)
    document_revisions = models.CharField(max_length=100, null=True)
    voucher_date = models.DateField(null=True)
    voucher_amount = models.IntegerField(null=True)
    prepared_by = models.CharField(max_length=50, null=True)
    reviewed_and_received_by = models.CharField(max_length=50, null=True)
    total = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    net_settlement = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    excess_cash_advance = models.BooleanField(default=False, null=True, blank=True)
    excess_actual_expense = models.BooleanField(default=False, null=True, blank=True)
    excess_actual_expense_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True)
    remarks = models.CharField(max_length=50, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["voucher_no"], name="unique_voucherliquidation_voucher_no"),
            models.CheckConstraint(
                condition=Q(voucher_amount__gte=0) & Q(total__gte=0) & Q(net_settlement__gte=0),
                name="check_voucherliquidation_amounts_nonnegative",
            ),
        ]

    def __str__(self):
        return (
            str(self.id)
            if self.voucher_no in (None, "")
            else self.voucher_no
        )

    def save(self, *args, **kwargs):
        # Only save the latest control no if self control no is None
        if self.voucher_no in (None, ""):
            # Format it to always start with "000"
            self.voucher_no = f"000{next_sequential_number(VoucherLiquidation, 'voucher_no')}"

        super().save(*args, **kwargs)


class VoucherExpense(TimestampModel):

    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    voucher_liquidation = models.ForeignKey(to=VoucherLiquidation, on_delete=models.CASCADE, related_name='expenses')
    date = models.DateField(null=True)
    particulars = models.CharField(max_length=50, null=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="check_voucherexpense_amount_nonnegative"),
        ]

    def __str__(self):
        return (
            str(self.id)
            if self.voucher_liquidation.voucher_no in (None, "")
            else self.voucher_liquidation.voucher_no
        )