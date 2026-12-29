from typing import Type, List, Dict
from django.db import models
from django.db.models import Sum


def create_bulk_items(
    main_model: Type[models.Model],
    child_model: Type[models.Model],
    main_data: Dict,
    children_data: List[Dict],
    foreign_key_name=None
):

    """
    Creates a main_model instance and bulk creates related child_model instances.

    Args:
        main_model (Model): The Django model class for the main object.
        child_model (Model): The Django model class for the child objects.
        main_data (dict): Data for creating the main object.
        children_data (list of dict): List of data dicts for the child objects.
        foreign_key_name (str): The name of the foreign key field in the child model that links to the main model.

    Returns:
        The created main_model instance.
    """

    main_instance = main_model.objects.create(**main_data)

    items = [
        child_model(**{foreign_key_name: main_instance, **item})
        for item in children_data
    ]

    child_model.objects.bulk_create(items)
    return main_instance


def refresh_total(
    instance: models.Model,
    related_field: str,
    total_field: str = "total",
):
    """
    Recompute `instance.total_field` as the sum of `<related_field>.amount`
    and persist it. Shared by purchase order / petty cash / voucher
    liquidation totals.
    """
    total = getattr(instance, related_field).aggregate(total=Sum("amount"))["total"] or 0
    setattr(instance, total_field, total)
    instance.save(update_fields=[total_field])
    return instance


def update_parent_and_children(
    instance: models.Model,
    parent_fields: Dict,
    children_data: List[Dict],
    children_attr: str,
    child_lookup_key: str,
):
    """
    Shared body of the "parent + existing children" update() methods:

    - Applies `parent_fields` to `instance` and saves it.
    - Updates existing children (from `<children_attr>`) whose id matches
      the `child_lookup_key` entry of each `children_data` payload.

    Returns the updated parent instance. Used by the update() methods of
    purchase request/order, petty cash, delivery record, voucher and
    record serializers.
    """
    for attr, value in parent_fields.items():
        setattr(instance, attr, value)

    instance.save()

    # Convert keys to string for comparison
    existing_items = {str(item.id): item for item in getattr(instance, children_attr).all()}

    # Update existing children
    for item_data in children_data:
        item_id = str(item_data.get(child_lookup_key))

        if item_id and item_id in existing_items:
            item_instance = existing_items[item_id]

            for attr, value in item_data.items():
                setattr(item_instance, attr, value)

            item_instance.save()

    return instance