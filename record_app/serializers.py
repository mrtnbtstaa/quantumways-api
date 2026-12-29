from rest_framework import serializers
from .models import Record, RecordItem
from quantumways.utils import validate_positive, raise_validation, CustomCharField
from quantumways.services.services import create_bulk_items, update_parent_and_children
from django.db.models import Sum
from decimal import Decimal, InvalidOperation
from django.db import transaction

class AddRecordItemsSerializer(serializers.ModelSerializer):
    
    pr_no = serializers.IntegerField(
        error_messages={
            "blank": "Pr no cannot be blank",
            "null": "Pr no cannot have null value",
            "invalid": "Invalid pr no value"
        }
    )
    pcv_no = serializers.IntegerField(
        error_messages={
            "blank": "Pcv no cannot be blank",
            "null": "Pcv no cannot have null value",
            "invalid": "Invalid pcv no value"
        }
    )
    dr_no = serializers.IntegerField(
        error_messages={
            "blank": "Dr no cannot be blank",
            "null": "Dr no cannot have null value",
            "invalid": "Invalid dr no value"
        }
    )
    vl = serializers.IntegerField(
        error_messages={
            "blank": "Vl no cannot be blank",
            "null": "Vl no cannot have null value",
            "invalid": "Invalid vl no value"
        }
    )
    po_no = serializers.IntegerField(
        error_messages={
            "blank": "Po no cannot be blank",
            "null": "Po no cannot have null value",
            "invalid": "Invalid Po no value"
        }
    )
    project_site = CustomCharField(
        blank_message="Project site cannot be blank",
        required_message="Project site is required"
    )
    person_in_charge = CustomCharField(
        blank_message="Person in charge cannot be blank",
        required_message="Person in charge is required"
    )
    equipment = CustomCharField(
        blank_message="Equipment cannot be blank",
        required_message="Equipment is required"
    )
    supplier = CustomCharField(
        blank_message="Supplier cannot be blank",
        required_message="Supplier is required"
    )
    type_of_receipt = CustomCharField(
        blank_message="Type of receipt cannot be blank",
        required_message="Type of receipt is required"
    )
    invoice_receipt_no = CustomCharField(
        blank_message="Invoice receipt no cannot be blank",
        required_message="Invoice receipt no is required"
    )
    receipt_issued_to = CustomCharField(
        blank_message="Receipt issued to cannot be blank",
        required_message="Receipt issued to is required"
    )
    qty = serializers.FloatField(
        error_messages={
            "blank": "Quantity cannot be blank",
            "null": "Quantity cannot have null value",
            "invalid": "Invalid quantity value"
        }
    )
    unit = CustomCharField(
        blank_message="Unit cannot be blank",
        required_message="Unit is required"
    )
    product_name = CustomCharField(
        blank_message="Product name cannot be blank",
        required_message="Product name is required"
    )
    item_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Item price cannot be blank",
            "null": "Item price cannot have null value",
            "invalid": "Invalid item price value"
        }
    )
    item_unit = CustomCharField(
        blank_message="Item unit cannot be blank",
        required_message="Item unit is required"
    )

    class Meta:
        model = RecordItem
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at', 'id', 'record', 'total_amount', 'supplier_receipt_amount']


    def validate(self, attrs):

        validate_positive(attrs["pr_no"], "Pr no")
        validate_positive(attrs["pcv_no"], "Pcv no")
        validate_positive(attrs["dr_no"], "Dr no")
        validate_positive(attrs["vl"], "Vl no")
        validate_positive(attrs["po_no"], "Po no")

        return attrs

class AddRecordSerializer(serializers.ModelSerializer):

    date = serializers.DateField(input_formats=['%m/%d/%Y'], error_messages={
        "invalid": "Date must use this format: MM/DD/YYYY"
    })
    petty_cash_given = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Petty cash given cannot be blank",
            "null": "Petty cash given cannot have null value",
            "invalid": "Invalid petty cash given value"
        }
    )

    items = AddRecordItemsSerializer(many=True)

    class Meta:
        model = Record
        fields = ['date', 'petty_cash_given', 'items']

    
    def validate_petty_cash_given(self, value):

        return validate_positive(value, "Petty cash given")


    def create(self, validated_data):
        
        try:

            with transaction.atomic():

                items_data = validated_data.pop('items')
                
                for item in items_data:
                    try:

                        qty = Decimal(str(item.get("qty", 0)))
                        item_price = Decimal(str(item.get("item_price", 0)))
                        total_amount = item["total_amount"] = qty * item_price
                        item["supplier_receipt_amount"] = total_amount

                    except (InvalidOperation, TypeError):
                        item["total_amount"] = None
                        item["supplier_receipt_amount"] = None

                records = create_bulk_items(
                    main_model=Record,
                    child_model=RecordItem,
                    main_data=validated_data,
                    children_data=items_data,
                    foreign_key_name='record'
                )

                total_amount_per_person = records.items.aggregate(total=Sum('supplier_receipt_amount'))['total'] or 0
                records.amount_site_per_person = total_amount_per_person


                remaining_amount_refunded = abs(total_amount_per_person - validated_data.get('petty_cash_given'))
                records.amount_refunded = remaining_amount_refunded
     
                records.save(update_fields=['amount_site_per_person', 'amount_refunded'])


                return records
            
        except Exception as e:
            raise_validation(e)

class ViewRecordItemSerializer(serializers.ModelSerializer):

    record_item_id = serializers.UUIDField(source='id')

    class Meta: 
        model = RecordItem
        fields = ['record_item_id', 'pr_no', 'pcv_no', 'dr_no', 'vl', 'po_no', 'project_site', 'supplier', 'type_of_receipt']


class ViewRecordSerializer(serializers.ModelSerializer):
    date = serializers.DateField(format='%m/%d/%Y')
    items = ViewRecordItemSerializer(many=True)
    record_id = serializers.UUIDField(source='id')

    class Meta:
        model = Record
        fields = ['record_id', 'date', 'items']


class SearchRecordSerializer(serializers.ModelSerializer):
    date = serializers.DateField(format='%m/%d/%Y')
    items = ViewRecordItemSerializer(many=True)
    record_id = serializers.UUIDField(source='id')

    class Meta:
        model = Record
        fields = ['record_id', 'date', 'items']


class ViewRecordItemDetailsSerializer(serializers.ModelSerializer):

    record_item_id = serializers.UUIDField(source='id')

    class Meta:
        model = RecordItem
        fields = [
            'record_item_id', 'pr_no', 'pcv_no',
            'dr_no', 'vl', 'po_no', 'project_site',
            'person_in_charge', 'equipment', 'supplier',
            'type_of_receipt', 'invoice_receipt_no', 'receipt_issued_to',
            'qty', 'unit', 'product_name', 'item_price', 'item_unit',
            'total_amount', 'supplier_receipt_amount'
        ]


class ViewRecordDetailsSerializer(serializers.ModelSerializer):

    record_id = serializers.UUIDField(source='id')
    date = serializers.DateField(format='%m/%d/%Y')
    items = ViewRecordItemDetailsSerializer(many=True)
    class Meta:
        model = Record
        fields = ['record_id', 'date', 'amount_site_per_person', 'petty_cash_given', 'amount_refunded', 'items']




class UpdateRecordItemsSerializer(serializers.ModelSerializer):

    record_item_id = serializers.CharField()
    
    pr_no = serializers.IntegerField(
        error_messages={
            "blank": "Pr no cannot be blank",
            "null": "Pr no cannot have null value",
            "invalid": "Invalid pr no value"
        }
    )
    pcv_no = serializers.IntegerField(
        error_messages={
            "blank": "Pcv no cannot be blank",
            "null": "Pcv no cannot have null value",
            "invalid": "Invalid pcv no value"
        }
    )
    dr_no = serializers.IntegerField(
        error_messages={
            "blank": "Dr no cannot be blank",
            "null": "Dr no cannot have null value",
            "invalid": "Invalid dr no value"
        }
    )
    vl = serializers.IntegerField(
        error_messages={
            "blank": "Vl no cannot be blank",
            "null": "Vl no cannot have null value",
            "invalid": "Invalid vl no value"
        }
    )
    po_no = serializers.IntegerField(
        error_messages={
            "blank": "Po no cannot be blank",
            "null": "Po no cannot have null value",
            "invalid": "Invalid Po no value"
        }
    )
    project_site = CustomCharField(
        blank_message="Project site cannot be blank",
        required_message="Project site is required"
    )
    person_in_charge = CustomCharField(
        blank_message="Person in charge cannot be blank",
        required_message="Person in charge is required"
    )
    equipment = CustomCharField(
        blank_message="Equipment cannot be blank",
        required_message="Equipment is required"
    )
    supplier = CustomCharField(
        blank_message="Supplier cannot be blank",
        required_message="Supplier is required"
    )
    type_of_receipt = CustomCharField(
        blank_message="Type of receipt cannot be blank",
        required_message="Type of receipt is required"
    )
    invoice_receipt_no = CustomCharField(
        blank_message="Invoice receipt no cannot be blank",
        required_message="Invoice receipt no is required"
    )
    receipt_issued_to = CustomCharField(
        blank_message="Receipt issued to cannot be blank",
        required_message="Receipt issued to is required"
    )
    qty = serializers.FloatField(
        error_messages={
            "blank": "Quantity cannot be blank",
            "null": "Quantity cannot have null value",
            "invalid": "Invalid quantity value"
        }
    )
    unit = CustomCharField(
        blank_message="Unit cannot be blank",
        required_message="Unit is required"
    )
    product_name = CustomCharField(
        blank_message="Product name cannot be blank",
        required_message="Product name is required"
    )
    item_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Item price cannot be blank",
            "null": "Item price cannot have null value",
            "invalid": "Invalid item price value"
        }
    )
    item_unit = CustomCharField(
        blank_message="Item unit cannot be blank",
        required_message="Item unit is required"
    )
    supplier_receipt_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Supplier receipt amount cannot be blank",
            "null": "Supplier receipt amount cannot have null value",
            "invalid": "Invalid supplier receipt amount value"
        }
    )

    class Meta:
        model = RecordItem
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at', 'total_amount', 'record']


    def validate(self, attrs):

        validate_positive(attrs["pr_no"], "Pr no")
        validate_positive(attrs["pcv_no"], "Pcv no")
        validate_positive(attrs["dr_no"], "Dr no")
        validate_positive(attrs["vl"], "Vl no")
        validate_positive(attrs["po_no"], "Po no")

        return attrs

class UpdateRecordsSerializer(serializers.ModelSerializer):

    date = serializers.DateField(input_formats=['%m/%d/%Y'], error_messages={
        "invalid": "Date must use this format: MM/DD/YYYY"
    })
    petty_cash_given = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Petty cash given cannot be blank",
            "null": "Petty cash given cannot have null value",
            "invalid": "Invalid petty cash given value"
        }
    )
    items = UpdateRecordItemsSerializer(many=True)

    class Meta:
        model = Record
        fields = ['date', 'petty_cash_given', 'items']
        read_only_fields = ['id']

    
    def validate_petty_cash_given(self, value):

        return validate_positive(value, "Petty cash given")

    def update(self, instance, validated_data):

        # Extract the nested data items
        items_data = validated_data.pop('items')

        update_parent_and_children(
            instance,
            parent_fields=validated_data,
            children_data=items_data,
            children_attr='items',
            child_lookup_key='record_item_id',
        )

        total_amount_per_person = instance.items.aggregate(total=Sum('supplier_receipt_amount'))['total'] or 0
        instance.amount_site_per_person = total_amount_per_person


        remaining_amount_refunded = abs(total_amount_per_person - validated_data.get('petty_cash_given'))
        instance.amount_refunded = remaining_amount_refunded

        instance.save(update_fields=['amount_site_per_person', 'amount_refunded'])

        return instance

