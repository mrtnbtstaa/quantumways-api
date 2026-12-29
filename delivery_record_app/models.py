from django.db import models
from quantumways.models import TimestampModel
from quantumways.utils import next_sequential_number
import uuid
from cloudinary_storage.storage import MediaCloudinaryStorage



class DeliveryRecord(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    dr_no = models.CharField(max_length=100, null=True, blank=True)
    document_revisions = models.CharField(max_length=100, null=True)
    date = models.DateField(null=True)
    origin_from = models.CharField(max_length=100, null=True)
    delivered_by = models.CharField(max_length=100, null=True)
    delivered_to = models.CharField(max_length=100, null=True)
    received_by = models.CharField(max_length=100, null=True, blank=True)
    approved_by = models.ImageField(upload_to='delivery_record/', storage=MediaCloudinaryStorage(), max_length=1000, null=True, blank=True)
    remarks = models.CharField(max_length=100, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"]),
        ]
        constraints = [
            models.UniqueConstraint(fields=["dr_no"], name="unique_deliveryrecord_dr_no"),
        ]

    def __str__(self):
        return (
            str(self.id)
            if self.dr_no in (None, "")
            else f"DR No: {self.dr_no}"
        )
    
    def save(self, *args, **kwargs):
        # Only save the latest control no if self control no is None
        if self.dr_no in (None, ""):
            # Format it to always start with "000"
            self.dr_no = f"000{next_sequential_number(DeliveryRecord, 'dr_no')}"

        super().save(*args, **kwargs)



class DeliveryItem(TimestampModel):
    id = models.UUIDField(primary_key=True, unique=True, default=uuid.uuid4, editable=False)
    delivery_record = models.ForeignKey(to=DeliveryRecord, on_delete=models.CASCADE, related_name='items')
    item_no = models.IntegerField(null=True, blank=True)
    quantity = models.IntegerField(null=True)
    unit = models.CharField(max_length=100, null=True)
    item_description = models.CharField(max_length=100, null=True)

    def __str__(self):
        return (
            str(self.id)
            if self.delivery_record.dr_no in (None, "")
            else f"DR No: {self.delivery_record.dr_no}"
        )

