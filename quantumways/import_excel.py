from collections import defaultdict
from io import BytesIO

from openpyxl import load_workbook
from rest_framework import serializers

from quantumways.utils import raise_validation


class BaseExcelImportSerializer(serializers.Serializer):
    """
    Shared scaffold for the "import xlsx" serializers.

    It takes care of the parts every import serializer repeats: validating the
    uploaded file, loading the workbook, extracting the header row, grouping
    the data rows, collecting per-group failures and raising the standard
    "Some rows failed to import." validation error.

    Subclasses set:

    - `group_key_column`: the first-row header used to group rows into one
      document (e.g. "PR No", "Control No", "NO.").
    - `group_key_label`: the key name used in failure dicts (e.g. "pr_no").

    and implement `import_row_group(group_key, rows)`, which creates the
    records for one group of rows and returns the created object (or a list
    of created objects, or None when the group was skipped). Anything raised
    inside is captured as a failure entry for that group.
    """

    excel_file = serializers.FileField()

    group_key_column = None
    group_key_label = None

    def validate(self, attrs):
        file = attrs.get("excel_file")

        if not file.name.endswith(".xlsx"):
            raise_validation("Only Excel files are allowed.")

        return attrs

    def should_group_row(self, row):
        """Decide whether a row belongs to a group. Rows without a group key are skipped."""
        return bool(row.get(self.group_key_column))

    def import_row_group(self, group_key, rows):
        """Import one group of rows. Return the created object(s) or None when skipped."""
        raise NotImplementedError

    def create(self, validated_data):

        excel_file = validated_data["excel_file"]
        wb = load_workbook(filename=BytesIO(excel_file.read()), data_only=True)
        sheet = wb.active

        headers = [cell.value for cell in sheet[1]]

        grouped_data = defaultdict(list)
        created = []
        failed_imports = []

        for rows in sheet.iter_rows(min_row=2, values_only=True):
            row_dict = dict(zip(headers, rows))

            if self.should_group_row(row_dict):
                grouped_data[row_dict.get(self.group_key_column)].append(row_dict)

        # Process each group
        for group_key, rows in grouped_data.items():
            try:
                created_item = self.import_row_group(group_key, rows)

                if created_item is not None:
                    created.append(created_item)

            except Exception as e:
                failed_imports.append({
                    self.group_key_label: group_key,
                    "error": str(e)
                })

        if failed_imports:
            raise serializers.ValidationError({
                "message": "Some rows failed to import.",
                "failures": failed_imports
            })

        return created
