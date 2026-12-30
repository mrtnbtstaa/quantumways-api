from rest_framework import serializers
from .models import PurchaseOrder, PurchaseItem, PurchaseAdditionalInformation, PurchaseProject, PurchaseVendee
from quantumways.utils import is_field_empty, raise_validation, CustomCharField, CustomIntegerField, CustomDecimalField, str_to_bool, validate_positive, RequiredDateField
# from quantumways.constants import RequestStatus
from quantumways.services.services import create_bulk_items, update_parent_and_children, refresh_total
from quantumways.import_excel import BaseExcelImportSerializer
from django.db import transaction
from datetime import datetime
from master_list_app.models import Supplier, Product

class AddPurchaseItemsInTopManagementSerializer(serializers.ModelSerializer):

    quantity = CustomIntegerField(
        blank_message="Quantity cannot be blank",
        required_message="Quantity is required"
    )
    description = CustomCharField(
        blank_message="Description cannot be blank",
        required_message="Description is required"
    )
    unit_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Unit price cannot be blank",
            "null": "Unit price cannot have null value",
            "invalid": "Invalid unit price value"
        }
    )
    unit = CustomCharField(
        blank_message="Unit cannot be blank",
        required_message="Unit is required"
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
        model = PurchaseItem
        fields = ['quantity', 'description', 'unit_price', 'unit', 'amount']


    def validate(self, attrs):

        quantity = attrs["quantity"]
        unit_price = attrs["unit_price"]
        amount = attrs["amount"]

        validate_positive(quantity, "Quantity", message="Quantity must be positive value")

        if is_field_empty(attrs["description"]):
            raise_validation("Description cannot be blank")

        if not Product.objects.filter(item__icontains=attrs["description"]).exists():
            raise_validation("No description found")

        validate_positive(unit_price, "Unit price", message="Unit price must be positive value")

        if is_field_empty(attrs["unit"]):
            raise_validation("Unit cannot be blank")

        validate_positive(amount, "Amount", message="Amount must be positive value")


        return attrs
    
class AddPurchaseVendeeInTopManagementSerializer(serializers.ModelSerializer):

    company_name = CustomCharField(
        blank_message="Company name cannot be blank",
        required_message="Company name is required"
    )
    address = CustomCharField(
        blank_message="Address cannot be blank",
        required_message="Address is required"
    )
    contact_person = CustomCharField(
        blank_message="Contact person cannot be blank",
        required_message="Contact person is required"
    )
    phone_email = CustomCharField(
        blank_message="Phone or email cannot be blank",
        required_message="Phone or email is required"
    )
   
    class Meta:
        model = PurchaseVendee
        fields = ['company_name', 'address', 'contact_person', 'phone_email']


    def validate(self, attrs):

        if is_field_empty(attrs["company_name"]):
            raise_validation("Company name cannot be blank")

        if not Supplier.objects.filter(item__icontains=attrs["company_name"]).exists():
            raise_validation("No Company name found")

        if is_field_empty(attrs["address"]):
            raise_validation("Address cannot be blank")
        
        if is_field_empty(attrs["contact_person"]):
            raise_validation("Contact person cannot be blank")

        if is_field_empty(attrs["phone_email"]):
            raise_validation("Phone or email cannot be blank")

        return attrs
    
class AddPurchaseProjectInTopManagementSerializer(serializers.ModelSerializer):

    project_name = CustomCharField(
        blank_message="Project name cannot be blank",
        required_message="Project name is required"
    )
    address = CustomCharField(
        blank_message="Address cannot be blank",
        required_message="Address is required"
    )
    contact_person = CustomCharField(
        blank_message="Contact person cannot be blank",
        required_message="Contact person is required"
    )
    phone_email = CustomCharField(
        blank_message="Phone or email cannot be blank",
        required_message="Phone or email is required"
    )
   
    class Meta:
        model = PurchaseProject
        fields = ['project_name', 'address', 'contact_person', 'phone_email']


    def validate(self, attrs):

        if is_field_empty(attrs["project_name"]):
            raise_validation("Project name cannot be blank")

        if is_field_empty(attrs["address"]):
            raise_validation("Address cannot be blank")
        
        if is_field_empty(attrs["contact_person"]):
            raise_validation("Contact person cannot be blank")

        if is_field_empty(attrs["phone_email"]):
            raise_validation("Phone or email cannot be blank")

        return attrs

class AddPurchaseAdditionalInformationInTopManagementSerializer(serializers.ModelSerializer):

    for_delivery = serializers.BooleanField(
        error_messages={
            "null": "For delivery cannot have null value",
            "invalid": "Invalid for delivery value"
        }
    ) 

    for_pick_up_by = serializers.BooleanField(
        error_messages={
            "null": "For pick up by cannot have null value",
            "invalid": "Invalid for pick up by value"
        }
    )

    for_pick_up_by_text = CustomCharField(
        blank_message="For pick up by cannot be blank",
        required_message="For pick up by is required",
        allow_null=True,
        allow_blank=True
    )

    remarks = CustomCharField(
        blank_message="Remarks cannot be blank",
        required_message="Remarks is required"
    )

   
    class Meta:
        model = PurchaseAdditionalInformation
        fields = ['for_delivery', 'for_pick_up_by', 'for_pick_up_by_text', 'remarks']


    def validate(self, attrs):

        if attrs.get('for_delivery', False) is None:
            raise_validation("For delivery cannot be blank")

        if attrs.get("for_pick_up_by", None) is None and is_field_empty(attrs.get('for_pick_up_by_text', None)):
            raise_validation("For pick up by cannot be blank")

        if is_field_empty(attrs["remarks"]):
            raise_validation("Remarks cannot be blank")

        return attrs


class AddPurchaseOrderInTopManagementSerializer(serializers.ModelSerializer):


    po_control_no = CustomCharField(
        None,
        None,
        required=False,
        allow_blank=True
    )
    document_revisions = CustomCharField(
        blank_message="Document revisions cannot be blank",
        required_message="Document revisions is required"
    )
    pr_no = CustomCharField(
        blank_message="Pr number cannot be blank",
        required_message="Pr number is required"
    )
    po_date = RequiredDateField(
        blank_message="Po date cannot be blank",
        error_messages={
            "null": "Po Date cannot be blank",
            "invalid": "Po Date must use this format: MM/DD/YY"
        },
        input_formats=['%m/%d/%y']
    )
    cash_payment = serializers.BooleanField(
        error_messages={
            "null": "Cash payment cannot have null value",
            "invalid": "Invalid cash payment value"
        }
    )

    cheque_payment = serializers.BooleanField(
        error_messages={
            "null": "Cheque payment cannot have null value",
            "invalid": "Invalid cheque payment value"
        }
    )

    vendee = AddPurchaseVendeeInTopManagementSerializer()
    project = AddPurchaseProjectInTopManagementSerializer()
    additional_information = AddPurchaseAdditionalInformationInTopManagementSerializer()
    items = AddPurchaseItemsInTopManagementSerializer(many=True)
   
    class Meta:
        model = PurchaseOrder
        fields = ['po_control_no', 'document_revisions', 'pr_no', 'po_date', 'cash_payment', 'cheque_payment', 'po_date', 'vendee', 'project', 'additional_information', 'items']

    def validate(self, attrs):

        po_control_no = attrs.get("po_control_no")

        if po_control_no and not str(po_control_no).startswith("F-"):
            raise_validation("PO Control No must always start with F-")

        if not str(attrs["pr_no"]).startswith("F-"):
            raise_validation("PR No must always start with F-")

        if po_control_no and PurchaseOrder.objects.filter(po_control_no=po_control_no).exists():
            raise_validation(f"PO Control No: {po_control_no} already exists")

        if PurchaseOrder.objects.filter(pr_no=attrs["pr_no"]).exists():
            raise_validation(f"PR No: {attrs["pr_no"]} already exists")


        if is_field_empty(attrs["pr_no"]):
            raise_validation("Pr number cannot be blank")

        if is_field_empty(attrs["document_revisions"]):
            raise_validation("Document revisions cannot be blank")

        return attrs
    
    def create(self, validated_data):
        
        # Extract the nested serializers data
        purchase_vendee_data = validated_data.pop('vendee')
        purchase_project_data = validated_data.pop('project')
        purchase_additional_information_data = validated_data.pop('additional_information')
        purchase_items_data = validated_data.pop('items')


        with transaction.atomic():

            try:
                
                # Create the purchase order associated with the purchase items
                purchase_order = create_bulk_items(
                    main_model=PurchaseOrder,
                    child_model=PurchaseItem,
                    main_data=validated_data,
                    children_data=purchase_items_data,
                    foreign_key_name='purchase_order'
                )

                refresh_total(purchase_order, 'items', total_field='total_amount')

                # Create the purchase vendee
                purchase_vendee = PurchaseVendee.objects.create(purchase_order=purchase_order, **purchase_vendee_data)

                # Create the purchase project
                purchase_project = PurchaseProject.objects.create(purchase_order=purchase_order, **purchase_project_data)

                # Create the purchase additional information
                purchase_additional_information = PurchaseAdditionalInformation.objects.create(purchase_order=purchase_order, **purchase_additional_information_data)

                return purchase_order


            except Exception as e:
                raise_validation("Something went wrong when creating the data")

class ImportXlxsInPurchaseOrdersSerializer(BaseExcelImportSerializer):

    group_key_column = 'PO Control No'
    group_key_label = "pr_no"

    def import_row_group(self, pr_no, rows):

        first = rows[0]

        if PurchaseOrder.objects.filter(po_control_no=first["PO Control No"]).exists():
            return None

        pr_data = {
            "po_control_no": first["PO Control No"],
            "document_revisions": first["Document Revisions"],
            "pr_no": first["PR Number"],
            "po_date": datetime.strptime(first["PO Date"], '%m/%d/%y').date(),
            "cash_payment": str_to_bool(first["Cash Payment"]),
            "cheque_payment": str_to_bool(first["Cheque Payment"]),
            "total_amount": 0
        }

        items_data = [
            {
                "quantity": row['Qty'],
                "description": row['Description'],
                "unit_price": row['Unit Price'],
                "unit": row['Unit'],
                "amount": row['Amount']
            }
            for row in rows
        ]

        purchase_order = create_bulk_items(
            main_model=PurchaseOrder,
            child_model=PurchaseItem,
            main_data=pr_data,
            children_data=items_data,
            foreign_key_name='purchase_order'
        )

        refresh_total(purchase_order, 'items', total_field='total_amount')

        PurchaseVendee.objects.create(
            purchase_order=purchase_order,
            company_name=first["Company Name"],
            address=first["Address"],
            contact_person=first["Contact Person"],
            phone_email=first["Phone/Email"]
        )

        PurchaseProject.objects.create(
            purchase_order=purchase_order,
            project_name=first["Project Name"],
            address=first["Address"],
            contact_person=first["Contact Person"],
            phone_email=first["Phone/Email"]
        )

        PurchaseAdditionalInformation.objects.create(
            purchase_order=purchase_order,
            for_delivery=str_to_bool(first.get("For Delivery", False)),
            for_pick_up_by=str_to_bool(first.get("For pick up by", False)),
            for_pick_up_by_text=first.get("For pick up by text", ""),
            remarks=first["Remarks"]
        )

        return purchase_order


class ViewPurchaseOrderInTopManagementSerializer(serializers.ModelSerializer):
    purchase_order_id = serializers.UUIDField(source='id')
    class Meta:
        model = PurchaseOrder
        fields = ['purchase_order_id', 'po_control_no', 'po_date', 'pr_no']


class SearchPurchaseOrderInTopManagementSerializer(serializers.ModelSerializer):
    purchase_order_id = serializers.UUIDField(source='id')
    class Meta:
        model = PurchaseOrder
        fields = ['purchase_order_id', 'po_control_no', 'po_date', 'pr_no']


class ViewPurchaseVendeeDetailsInTopManagementSerializer(serializers.ModelSerializer):

    purchase_vendee_id = serializers.UUIDField(source='id')

    class Meta:
        model = PurchaseVendee
        fields = ['purchase_vendee_id', 'company_name', 'address', 'contact_person', 'phone_email']

class ViewPurchaseProjectDetailsInTopManagementSerializer(serializers.ModelSerializer):

    purchase_project_id = serializers.UUIDField(source='id')

    class Meta:
        model = PurchaseProject
        fields = ['purchase_project_id', 'project_name', 'address', 'contact_person', 'phone_email']

class ViewPurchaseAdditionalInformationDetailsInTopManagementSerializer(serializers.ModelSerializer):

    purchase_additional_info_id = serializers.UUIDField(source='id')

    class Meta:
        model = PurchaseAdditionalInformation
        fields = ['purchase_additional_info_id', 'for_delivery', 'for_pick_up_by', 'for_pick_up_by_text', 'remarks']

class ViewPurchaseItemsDetailsInTopManagementSerializer(serializers.ModelSerializer):

    purchase_item_id = serializers.UUIDField(source='id')
    amount = CustomDecimalField(max_digits=12, decimal_places=2)

    class Meta:
        model = PurchaseItem
        fields = ['purchase_item_id', 'quantity', 'description', 'unit_price', 'unit', 'amount']

class ViewPurchaseOrderDetailsInTopManagementSerializer(serializers.ModelSerializer):
    
    purchase_order_id = serializers.UUIDField(source='id')
    vendee = ViewPurchaseVendeeDetailsInTopManagementSerializer()
    project = ViewPurchaseProjectDetailsInTopManagementSerializer()
    additional_information = ViewPurchaseAdditionalInformationDetailsInTopManagementSerializer()
    items = ViewPurchaseItemsDetailsInTopManagementSerializer(many=True)
    total_amount = CustomDecimalField(max_digits=12, decimal_places=2)
    po_date = serializers.DateField(format='%m/%d/%y', input_formats=['%m/%d/%y'])
    class Meta:
        model = PurchaseOrder
        fields = [
            'purchase_order_id' ,'pr_no', 'document_revisions', 'cash_payment',
            'cheque_payment', 'total_amount', 'po_date', 'vendee', 'project',
            'additional_information', 'items'
        ]


class UpdatePurchaseVendeeSerializer(serializers.ModelSerializer):
    purchase_vendee_id = CustomCharField(
        source="id",
        blank_message="Id must be present to update the purchase items",
        required_message="Id is required"
    )
    company_name = CustomCharField(
        blank_message="Company name cannot be blank",
        required_message="Company name is required"
    )
    address = CustomCharField(
        blank_message="Address cannot be blank",
        required_message="Address is required"
    )
    contact_person = CustomCharField(
        blank_message="Contact person cannot be blank",
        required_message="Contact person is required"
    )
    phone_email = CustomCharField(
        blank_message="Phone or email cannot be blank",
        required_message="Phone or email is required",
    )
    

    class Meta:
        model = PurchaseVendee
        fields = ['purchase_vendee_id', 'company_name', 'address', 'contact_person', 'phone_email']

    def validate(self, attrs):

        if is_field_empty(attrs["id"]):
            raise_validation("Id must be present to update the purchase items")

        if is_field_empty(attrs["company_name"]):
            raise_validation("Company name cannot be blank")

        if is_field_empty(attrs["address"]):
            raise_validation("Address cannot be blank")

        if is_field_empty(attrs["contact_person"]):
            raise_validation("Contact person cannot be blank")

        if is_field_empty(attrs["phone_email"]):
            raise_validation("Phone or email cannot be blank")

        return attrs
    
class UpdatePurchaseProjectSerializer(serializers.ModelSerializer):

    purchase_project_id  = CustomCharField(
        blank_message="Id must be present to update the purchase items",
        required_message="Id is required",
        source='id'
    )
    project_name = CustomCharField(
        blank_message="Project name cannot be blank",
        required_message="Project name is required"
    )
    address = CustomCharField(
        blank_message="Address cannot be blank",
        required_message="Address is required"
    )
    contact_person = CustomCharField(
        blank_message="Contact person cannot be blank",
        required_message="Contact person is required"
    )
    phone_email = CustomCharField(
        blank_message="Phone or email cannot be blank",
        required_message="Phone or email is required",
    )
    
    class Meta:
        model = PurchaseProject
        fields = ['purchase_project_id', 'project_name', 'address', 'contact_person', 'phone_email']

    def validate(self, attrs):

        if is_field_empty(attrs["id"]):
            raise_validation("Purchase Project ID is required for updating")

        if is_field_empty(attrs["project_name"]):
            raise_validation("Project name cannot be blank")

        if is_field_empty(attrs["address"]):
            raise_validation("Address cannot be blank")

        if is_field_empty(attrs["contact_person"]):
            raise_validation("Contact person cannot be blank")

        if is_field_empty(attrs["phone_email"]):
            raise_validation("Phone or email cannot be blank")

        return attrs


class UpdatePurchaseAdditionalInformationSerializer(serializers.ModelSerializer):

    purchase_additional_info_id = CustomCharField(
        blank_message="Id must be present to update the purchase items",
        required_message="Id is required",
        source="id"
    )
    for_delivery = serializers.BooleanField(
        error_messages={
            "null": "For delivery cannot have null value",
            "invalid": "Invalid for delivery value"
        }
    ) 

    for_pick_up_by = serializers.BooleanField(
        error_messages={
            "null": "For pick up by cannot have null value",
            "invalid": "Invalid for pick up by value"
        }
    )

    for_pick_up_by_text = CustomCharField(
        blank_message="For pick up by cannot be blank",
        required_message="For pick up by is required",
        allow_null=True,
        allow_blank=True
    )
    remarks = CustomCharField(
        blank_message="Remarks cannot be blank",
        required_message="Remarks is required"
    )


    class Meta:
        model = PurchaseAdditionalInformation
        fields = ['purchase_additional_info_id', 'for_delivery', 'for_pick_up_by', 'for_pick_up_by_text', 'remarks']

    def validate(self, attrs):

        if is_field_empty(attrs["id"]):
            raise_validation("Id must be present to update the purchase items")

        if attrs.get('for_delivery', False) is None:
            raise_validation("For delivery cannot be blank")

        if attrs.get("for_pick_up_by", None) is None and is_field_empty(attrs.get('for_pick_up_by_text', None)):
            raise_validation("For pick up by cannot be blank")

        if is_field_empty(attrs["remarks"]):
            raise_validation("Remarks cannot be blank")

        return attrs
    
class UpdatePurchaseItemsSerializer(serializers.ModelSerializer):

    purchase_item_id = CustomCharField(
        blank_message="Id must be present to update the purchase items",
        required_message="Id is required",
    )
    quantity = CustomIntegerField(
        blank_message="Quantity cannot be blank",
        required_message="Quantity is required"
    )
    description = CustomCharField(
        blank_message="Description cannot be blank",
        required_message="Description is required"
    )
    unit_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        error_messages={
            "blank": "Unit price cannot be blank",
            "null": "Unit price cannot have null value",
            "invalid": "Invalid unit price value"
        }
    )
    unit = CustomCharField(
        blank_message="Unit cannot be blank",
        required_message="Unit is required"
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
        model = PurchaseItem
        fields = ['purchase_item_id', 'quantity', 'description', 'unit_price', 'unit', 'amount']

    def validate(self, attrs):

        if is_field_empty(attrs["purchase_item_id"]):
            raise_validation("Id must be present to update the purchase items")

        if attrs["quantity"] is None:
            raise_validation("Quantity cannot be blank")

        validate_positive(attrs["quantity"], "Quantity", message="Quantity must be positive value")

        if is_field_empty(attrs["description"]):
            raise_validation("Description cannot be blank")

        validate_positive(attrs["unit_price"], "Unit price", message="Unit price must be positive value")

        if is_field_empty(attrs["unit"]):
            raise_validation("Unit cannot be blank")

        if attrs["amount"] is None:
            raise_validation("Amount cannot be blank")

        validate_positive(attrs["amount"], "Amount", message="Amount must be positive value")

        return attrs

class UpdatePurchaseOrderSerializer(serializers.ModelSerializer):

    document_revisions = CustomCharField(
        blank_message="Document revisions cannot be blank",
        required_message="Document revisions is required"
    )
    pr_no = CustomCharField(
        blank_message="PR No cannot be blank",
        required_message="PR No is required"
    )
    po_date = RequiredDateField(
        blank_message="PO Date cannot be blank",
        format='%m/%d/%y', input_formats=['%m/%d/%y'],
        error_messages={
            "blank": "PO Date cannot be blank",
            "invalid": "PO Date must use this format: MM/DD/YY"
        }
    )
    cash_payment = serializers.BooleanField(
        error_messages={
            "null": "Cash payment cannot have null value",
            "invalid": "Invalid cash payment value"
        }
    )

    cheque_payment = serializers.BooleanField(
        error_messages={
            "null": "Cheque payment cannot have null value",
            "invalid": "Invalid cheque payment value"
        }
    )
    vendee = UpdatePurchaseVendeeSerializer()
    project = UpdatePurchaseProjectSerializer()
    additional_information = UpdatePurchaseAdditionalInformationSerializer()
    items = UpdatePurchaseItemsSerializer(many=True)

    class Meta:
        model = PurchaseOrder
        fields = [
            'po_control_no', 'document_revisions', 'pr_no',
            'cash_payment', 'cheque_payment', 'po_date',
            'vendee', 'project', 'additional_information',
            'items'
        ]


    def validate(self, attrs):

        if is_field_empty(attrs["document_revisions"]):
            raise_validation("Document revisions cannot be blank")

        if is_field_empty(attrs["pr_no"]):
            raise_validation("Pr No cannot be blank")

        return attrs
    
    def update(self, instance, validated_data): 

        # Extract the nested data items
        vendee_data = validated_data.pop('vendee')
        project_data = validated_data.pop('project')
        additional_information_data = validated_data.pop('additional_information')
        items_data = validated_data.pop('items')

        # Update the purchase order and its existing purchase items
        update_parent_and_children(
            instance,
            parent_fields=validated_data,
            children_data=items_data,
            children_attr='items',
            child_lookup_key='purchase_item_id',
        )

        # Updating purchase vendee
        for attr, value in vendee_data.items():
            setattr(instance.vendee, attr, value)
        instance.vendee.save()


        # Updating purchase project
        for attr, value in project_data.items():
            setattr(instance.project, attr, value)
        instance.project.save()

        # Updating purchase additional information
        for attr, value in additional_information_data.items():
            setattr(instance.additional_information, attr, value)
        instance.additional_information.save()

        refresh_total(instance, 'items', total_field='total_amount')

        return instance