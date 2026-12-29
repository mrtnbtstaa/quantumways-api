from rest_framework import status, mixins, generics
from quantumways.utils import response_message_utils
from rest_framework.permissions import IsAuthenticated
from .models import ActivityLog
from quantumways.permissions import AllRoles
from django.db.models import Q
from .serializers import (
    ViewActivityLogSerializer
)

class ActivityLogView(
    mixins.ListModelMixin,
    mixins.DestroyModelMixin,
    generics.GenericAPIView
):
    permission_classes = [IsAuthenticated, AllRoles]
    serializer_class = ViewActivityLogSerializer
    queryset = ActivityLog.objects.all()
    lookup_field = 'id'
    lookup_url_kwarg = 'activity_log_id'

    def base_get_queryset(self):
        return ActivityLog.objects.select_related(
            'users', 'users__user_role', 'content_type'
        )

    def get_queryset(self):

        base_qs = self.base_get_queryset()

        if self.request.method == "GET":

            search = self.request.query_params.get('search')

            if search:
                return base_qs.order_by('created_at').filter(
                    Q(changes__icontains=search) |
                    Q(users__first_name__icontains=search) |
                    Q(users__last_name__icontains=search)
                )

            if self.kwargs.get(self.lookup_url_kwarg) is None:
                return base_qs.all().order_by('created_at')
            return base_qs.filter(id=self.kwargs.get(self.lookup_url_kwarg))

        if self.request.method == "DELETE":
            return base_qs.filter(id=self.kwargs.get(self.lookup_url_kwarg))

        return base_qs

    def get(self, request, *args, **kwargs):


        search = request.query_params.get('search')

        if search is None:

            serializer = self.list(self.get_queryset())

            return response_message_utils(
                message="List of activity logs",
                data=serializer.data,
                status_code=status.HTTP_200_OK
            )

        else:

            paginator = self.pagination_class()

            paginated_data = paginator.paginate_queryset(self.get_queryset(), request)

            if not paginated_data:
                return response_message_utils(
                    message="No activity logs found",
                    status_code=status.HTTP_404_NOT_FOUND
                )

            serializer = self.get_serializer(paginated_data, many=True)

            paginated_response = paginator.get_paginated_response(serializer.data)

            return response_message_utils(
                message="Found activity logs",
                data=paginated_response.data,
                status_code=status.HTTP_200_OK
            )


    def delete(self, request, *args, **kwargs):


        delete_activity_log = self.get_queryset().first()

        if delete_activity_log is None:
            return response_message_utils(
                message="No id found from activity logs",
                status_code=status.HTTP_404_NOT_FOUND
            )

        self.perform_destroy(delete_activity_log)

        return response_message_utils(
            message="Successfully delete",
            status_code=status.HTTP_200_OK
        )
