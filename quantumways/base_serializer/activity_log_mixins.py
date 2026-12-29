from django.contrib.contenttypes.models import ContentType
from activity_log_app.models import ActivityLog
from quantumways.create_activity_log import create_activity_log

class ActivityLogMixin:
    """
        Mixin to log activity after create/update/delete
    """
    created_activity_type_message = None
    created_activity_changes_message = None

    update_activity_type_message = None
    update_activity_changes_message = None

    delete_activity_type_message = None
    delete_activity_changes_message = None

    unique_control_no = None

    def log_activity(self, request, instance, activity_type=None, changes=None):
        """
            Only add log if "unique_control_no" is not None
        """
        if not self.unique_control_no:
            return

        unique_no = getattr(instance, self.unique_control_no, None) # Get the unique control number

        if not unique_no:
            return

        create_activity_log(
            request=request,
            activity_type=activity_type or self.created_activity_type_message,
            content_object=instance,
            unique_no=unique_no,
            changes=f"{changes or self.created_activity_changes_message} #{unique_no}"
        )

    def log_activity_bulk(self, request, instances, activity_type=None, changes=None):
        """
            Bulk variant of log_activity: writes all activity logs in one INSERT.
            Only add logs if "unique_control_no" is not None
        """
        if not self.unique_control_no:
            return []

        activity_type = activity_type or self.created_activity_type_message
        changes_template = changes or self.created_activity_changes_message

        content_type = ContentType.objects.get_for_model(self.model)

        logs = []

        for instance in instances:
            unique_no = getattr(instance, self.unique_control_no, None) # Get the unique control number

            if not unique_no:
                continue

            logs.append(ActivityLog(
                users=getattr(request, 'user', None),
                activity_type=activity_type,
                content_type=content_type,
                object_id=instance.id,
                unique_no=unique_no,
                changes=f"{changes_template} #{unique_no}"
            ))

        if logs:
            ActivityLog.objects.bulk_create(logs)

        return logs