from .serializers import AssignUserFeaturePermissionsSerializer, AssignedPermissionDetailsSerializer
from rest_framework import generics, mixins, status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from .models import UserFeaturePermission, Feature
from quantumways.utils import extract_first_error_message, response_message_utils
from authentication_app.models import User

class AssignUserBasedPermissionsView(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    generics.GenericAPIView
):

    permission_classes = [IsAuthenticated]
    queryset = Feature.objects.all()
    lookup_url_kwarg = 'user_id'
    lookup_field = 'id'
    error_message = "Something went wrong while processing your requests"

    def get_serializer_class(self):
        if self.request.method == "GET":
            if self.kwargs.get(self.lookup_url_kwarg):
                return AssignedPermissionDetailsSerializer
        return AssignUserFeaturePermissionsSerializer


    def get_queryset(self):

        user_id = self.kwargs.get('user_id')
        user = User.objects.filter(id=user_id).first()

        if not user:
            raise NotFound("No user found")

        return UserFeaturePermission.objects.filter(user=user).select_related('feature')

    def post(self, request, *args, **kwargs):


        user_id = kwargs.get('user_id')
        user = User.objects.filter(id=user_id).first()

        if not user:
            raise NotFound("No user found")

        serializer = self.get_serializer(data=request.data, context={'user': user})


        if serializer.is_valid():
            self.perform_create(serializer)

            return response_message_utils(
                message="Successfully assigned permission",
                status_code=status.HTTP_201_CREATED
            )

        return response_message_utils(
            message=extract_first_error_message(serializer.errors),
            status_code=status.HTTP_400_BAD_REQUEST
        )


    def get(self, request, *args, **kwargs):



        queryset = self.get_queryset()


        serializer = self.get_serializer(queryset, many=True)

        return response_message_utils(
            message="Assigned Permissions",
            data=serializer.data,
            status_code=status.HTTP_200_OK
        )
