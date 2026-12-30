from rest_framework import serializers
from .models import VoucherExpense, VoucherLiquidation
from quantumways.utils import is_field_empty, raise_validation, CustomCharField, CustomDecimalField, str_to_bool, validate_positive, RequiredDateField
from quantumways.services.services import create_bulk_items, update_parent_and_children, refresh_total
from quantumways.import_excel import BaseExcelImportSerializer
from django.db import transaction
from decimal import Decimal
from datetime import datetime

class AddVoucherExpenseSerializer(serializers.ModelSerializer):

    date = RequiredDateField(
        blank_message="Date cannot be blank",
        error_messages={
            "invalid": "Date must use this format: YYYY-MM-DD"
        }
    )
    particulars = CustomCharField(
        blank_message="Particulars cannot be blank",
        required_message="Particulars is required"
    )
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Amount cannot be blank",
            "null": "Amount cannot have null value",
            "invalid": "Invalid amount value"
        }
    )

    class Meta:
        model = VoucherExpense
        fields = ['date', 'particulars', 'amount']


    def validate(self, attrs):

        if is_field_empty(attrs["particulars"]):
            raise_validation("Particulars cannot be blank")

        if isinstance(attrs["amount"], Decimal):
            if attrs["amount"] is None:
                raise_validation("Amount cannot be blank")

            validate_positive(attrs["amount"], "Amount")

        return attrs
    
class AddVoucherLiquidationSerializer(serializers.ModelSerializer):
    
    voucher_no = CustomCharField(
        None,
        None,
        required=False,
        allow_blank=True,
        allow_null=True
    )
    document_revisions = CustomCharField(
        blank_message="Document revisions cannot be blank",
        required_message="Document revisions is required"
    )
    voucher_date = RequiredDateField(
        blank_message="Voucher date cannot be blank",
        format='%m/%d/%Y',
        input_formats=['%m/%d/%Y'],
        error_messages={
            "invalid": "Voucher date must use this format: MM/DD/YYYY"
        }
    )
    voucher_amount = serializers.IntegerField(
        error_messages={
            "blank": "Voucher amount cannot be blank",
            "null": "Voucher amount cannot have null value",
            "invalid": "Invalid voucher amount value"
        }
    )
    prepared_by = CustomCharField(
        blank_message="Prepared by/date cannot be blank",
        required_message="Prepared by/date is required"
    )
    reviewed_and_received_by = CustomCharField(
        blank_message="Reviewed and received by/date cannot be blank",
        required_message="Reviewed and recieved by/date is required"
    )
    total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Total cannot be blank",
            "null": "Total cannot have null value",
            "invalid": "Invalid total value",
        }
    )
    net_settlement = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Net settlement cannot be blank",
            "null": "Net settlement have null value",
            "invalid": "Invalid net settlement value",
        }
    )
    excess_cash_advance = serializers.BooleanField(
        error_messages={
            "invalid": "Invalid excess cash advance value",
            "null": "excess cash advance cannot have null value"
        }
    )
    excess_actual_expense = serializers.BooleanField(
        error_messages={
            "invalid": "Invalid excess actual expense value",
            "null": "excess actual expense cannot have null value"
        }
    )
    excess_actual_expense_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Excess actual expense amount cannot be blank",
            "null": "Excess actual expense amount cannot have null value",
            "invalid": "Invalid excess actual expense amount value"
        }
    )
    remarks = CustomCharField(
        blank_message="Remarks cannot be blank",
        required_message="Remarks is required"
    )
    expenses = AddVoucherExpenseSerializer(many=True)

   
    class Meta:
        model = VoucherLiquidation
        fields = [
            'voucher_no', 'document_revisions', 'voucher_date',
            'voucher_amount', 'prepared_by', 'reviewed_and_received_by', 'total',
            'net_settlement', 'excess_cash_advance', 'excess_actual_expense',
            'excess_actual_expense_amount', 'remarks', 'expenses'
        ]

    def validate(self, attrs):

        voucher_no = attrs.get("voucher_no")

        if voucher_no and VoucherLiquidation.objects.filter(voucher_no=voucher_no).exists():
            raise_validation(f"Voucher no: {voucher_no} already exists")

        if is_field_empty(attrs["document_revisions"]):
            raise_validation("Document revisions cannot be blank")

        validate_positive(attrs["voucher_amount"], "Voucher amount")

        if is_field_empty(attrs["prepared_by"]):
            raise_validation("Prepared by/date cannot be blank")

        if is_field_empty(attrs["reviewed_and_received_by"]):
            raise_validation("Reviewed and received by/date cannot be blank")

        validate_positive(attrs["total"], "Total")

        validate_positive(attrs["net_settlement"], "Net settlement")

        if attrs.get('excess_cash_advance', False) is None:
            raise_validation("Excess cash advance cannot be blank")

        if attrs.get('excess_actual_expense', None) is None and attrs.get('excess_actual_expense_amount', None) is None:
           raise_validation("Excess Actual expense/amount cannot be blank") 
        
        if is_field_empty(attrs["remarks"]):
            raise_validation("Remarks cannote be blank")

        return attrs
    
    def create(self, validated_data):
        
        # Extract the nested serializers data
        expenses_data = validated_data.pop('expenses')


        with transaction.atomic():

            try:
                
                # Create the voucher liquidation associated with the voucher expenses
                voucher_liquidation = create_bulk_items(
                    main_model=VoucherLiquidation,
                    child_model=VoucherExpense,
                    main_data=validated_data,
                    children_data=expenses_data,
                    foreign_key_name='voucher_liquidation'
                )

                # total = VoucherExpense.objects.filter(
                #     voucher_liquidation=voucher_liquidation
                # ).aggregate(
                #     total=Coalesce(Sum('amount'), Value(0, output_field=DecimalField()))
                # )['total']

                # voucher_liquidation.total = total
                # voucher_liquidation.save(update_fields=['total'])
                return voucher_liquidation


            except Exception as e:
                raise_validation(f"Something went wrong when creating the data {e}")

class ImportXlsxInVoucherLiquidationSerializer(BaseExcelImportSerializer):

    group_key_column = "Voucher No"
    group_key_label = "vr_no"

    def import_row_group(self, vr_no, rows):

        first = rows[0]

        voucher_no = (
            f"000{first["Voucher No"]}"
            if not first["Voucher No"].startswith('000')
            else first["Voucher No"]
        )

        if VoucherLiquidation.objects.filter(voucher_no=voucher_no).exists():
            return None

        voucher_data = {
            "voucher_no": voucher_no,
            "document_revisions": first["Document Revisions"],
            "voucher_date": datetime.strptime(first["Voucher Date"], "%m/%d/%Y").date(),
            "voucher_amount": first["Voucher Amount"],
            "prepared_by": first["Prepared By/Date"],
            "reviewed_and_received_by": first["Reviewed and Received By/Date"],
            "net_settlement": first["Net Settlement"],
            "excess_cash_advance": str_to_bool(first["Excess Cash Advance"]),
            "excess_actual_expense": str_to_bool(first["Excess Actual Expense"]),
            "excess_actual_expense_amount": first["Excess Actual Expense Amount"],
            "remarks": first["Remarks"]
        }

        items_data = [
            {
                "date": datetime.strptime(row["Date"], "%Y/%m/%d").date(),
                "particulars": row['Particulars'],
                "amount": row['Amount'],
            }
            for row in rows
        ]

        voucher_liquidation = create_bulk_items(
            main_model=VoucherLiquidation,
            child_model=VoucherExpense,
            main_data=voucher_data,
            children_data=items_data,
            foreign_key_name='voucher_liquidation'
        )

        refresh_total(voucher_liquidation, 'expenses')

        return voucher_liquidation


def format_voucher_date(obj):
    """Format a VoucherLiquidation's date as M/D/YY (shared by the view serializers)."""
    date = obj.voucher_date
    if date:
        return f"{date.month}/{date.day}/{date.strftime('%y')}"
    return None


class ViewVoucherLiquidationSerializer(serializers.ModelSerializer):

    voucher_id = serializers.UUIDField(source='id')
    voucher_date = serializers.SerializerMethodField()

    class Meta:
        model = VoucherLiquidation
        fields = ['voucher_id', 'voucher_no', 'voucher_date']

    def get_voucher_date(self, obj):
        return format_voucher_date(obj)

class SearchVoucherLiquidationSerializer(serializers.ModelSerializer):

    voucher_id = serializers.UUIDField(source='id')
    voucher_date = serializers.SerializerMethodField()

    class Meta:
        model = VoucherLiquidation
        fields = ['voucher_id', 'voucher_no', 'voucher_date']


    def get_voucher_date(self, obj):
        return format_voucher_date(obj)

class ViewVoucherExpensesDetailsSerializer(serializers.ModelSerializer):

    voucher_expense_id = serializers.UUIDField(source='id')
    amount = CustomDecimalField(max_digits=12, decimal_places=2)
    date = serializers.DateField(format='%Y-%m-%d')

    class Meta:
        model = VoucherExpense
        fields = ['voucher_expense_id', 'date', 'particulars', 'amount']

class ViewVoucherLiquidationDetailsSerializer(serializers.ModelSerializer):
    
    voucher_date = serializers.SerializerMethodField()
    voucher_id = serializers.UUIDField(source='id')
    expenses = ViewVoucherExpensesDetailsSerializer(many=True)

    class Meta:
        model = VoucherLiquidation
        fields = [
            'voucher_id', 'voucher_no', 'document_revisions', 'voucher_date',
            'voucher_amount', 'prepared_by', 'reviewed_and_received_by', 'total',
            'net_settlement', 'excess_cash_advance', 'excess_actual_expense',
            'excess_actual_expense_amount', 'remarks', 'expenses'
        ]

    def get_voucher_date(self, obj):
        return format_voucher_date(obj)


class UpdateVoucherExpensesSerializer(serializers.ModelSerializer):

    voucher_expense_id = CustomCharField(
        blank_message="Voucher expense id cannot be blank",
        required_message="Voucher expense id is required for updating"
    )
    date = RequiredDateField(
        blank_message="Date cannot be blank",
        input_formats=['%Y-%m-%d'],
        error_messages={
            "invalid": "Date must use this format: YYYY-MM-DD"
        }
    )
    particulars = CustomCharField(
        blank_message="Particulars cannot be blank",
        required_message="Particulars is required"
    )
    amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Amount cannot be blank",
            "null": "Amout cannot have null value",
            "invalid": "Invalid amount value"
        }
    )

    class Meta:
        model = VoucherExpense
        fields = ['voucher_expense_id', 'date', 'particulars', 'amount']

    def validate(self, attrs):

        if is_field_empty(attrs["voucher_expense_id"]):
            raise_validation("Voucher expense ID is required for updating.")

        if is_field_empty(attrs["particulars"]):
            raise_validation("Particulars cannot be blank")

        validate_positive(attrs["amount"], "Amount")

        return attrs
    

class UpdateVoucherLiquidationSerializer(serializers.ModelSerializer):

    document_revisions = CustomCharField(
        blank_message="Document revisions cannot be blank",
        required_message="Document revisions is required"
    )

    voucher_date = RequiredDateField(
        blank_message="Voucher date cannot be blank",
        input_formats=['%m/%d/%y'],
        error_messages={
            "invalid": "Voucher Date must use this format: MM/DD/YY"
        }
    )
    voucher_amount = serializers.IntegerField(
        error_messages={
            "blank": "Voucher amount cannot be blank",
            "null": "Voucher amount cannot have null value",
            "invalid": "Invalid voucher amount value"
        }
    )
    prepared_by = CustomCharField(
        blank_message="Prepared by/date cannot be blank",
        required_message="Prepared by/date is required"
    )
    reviewed_and_received_by = CustomCharField(
        blank_message="Reviewed and received by/date cannot be blank",
        required_message="Reviewed and recieved by/date is required"
    )
    total = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Total cannot be blank",
            "null": "Total cannot have null value",
            "invalid": "Invalid total value",
        }
    )
    net_settlement = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Net settlement cannot be blank",
            "null": "Net settlement have null value",
            "invalid": "Invalid net settlement value",
        }
    )
    excess_cash_advance = serializers.BooleanField(
        error_messages={
            "invalid": "Invalid excess cash advance value",
            "null": "excess cash advance cannot have null value"
        }
    )
    excess_actual_expense = serializers.BooleanField(
        error_messages={
            "invalid": "Invalid excess actual expense value",
            "null": "excess actual expense cannot have null value"
        }
    )
    excess_actual_expense_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Excess actual expense amount cannot be blank",
            "null": "Excess actual expense amount cannot have null value",
            "invalid": "Invalid excess actual expense amount value"
        }
    )
    remarks = CustomCharField(
        blank_message="Remarks cannot be blank",
        required_message="Remarks is required"
    )
    expenses = UpdateVoucherExpensesSerializer(many=True)

    class Meta:
        model = VoucherLiquidation
        fields = [
            'voucher_no', 'document_revisions', 'voucher_date',
            'voucher_amount', 'prepared_by', 'reviewed_and_received_by', 'total',
            'net_settlement', 'excess_cash_advance', 'excess_actual_expense',
            'excess_actual_expense_amount', 'remarks', 'expenses'
        ]

    def validate(self, attrs):

        if is_field_empty(attrs["document_revisions"]):
            raise_validation("Document revisions cannot be blank")

        if attrs["voucher_amount"] < 0:
            raise_validation("Voucher amount must be a positive value")

        if is_field_empty(attrs["prepared_by"]):
            raise_validation("Prepared by/date cannot be blank")

        if is_field_empty(attrs["reviewed_and_received_by"]):
            raise_validation("Reviewed and received by/date cannot be blank")

        if attrs["total"] < 0:
            raise_validation("Total must be a positive value")

        if attrs["net_settlement"] < 0:
            raise_validation("Net settlement must be a positive value")

        if attrs.get('excess_cash_advance', False) is None:
            raise_validation("Excess cash advance cannot be blank")

        if attrs.get('excess_actual_expense', None) is None and attrs.get('excess_actual_expense_amount', None) is None:
           raise_validation("Excess Actual expense/amount cannot be blank") 
        
        if is_field_empty(attrs["remarks"]):
            raise_validation("Remarks cannote be blank")

        return attrs
    
    def update(self, instance, validated_data): 

        # Extract the nested data items
        expenses_data = validated_data.pop('expenses')

        # Updating voucher liquidation and its existing expenses
        update_parent_and_children(
            instance,
            parent_fields=validated_data,
            children_data=expenses_data,
            children_attr='expenses',
            child_lookup_key='voucher_expense_id',
        )

        return instance