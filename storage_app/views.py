from .models import File, Folder
from quantumways.base_feature_view import BaseFeatureView
from quantumways.base_serializer.base_feature_view_set import BaseFeatureViewSet
from django.http import StreamingHttpResponse
from django.db.models import Prefetch
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
import datetime
from cloudinary import CloudinaryImage
from quantumways.utils import extract_first_error_message, response_message_utils
import logging
import os
import tempfile
import zipfile
import requests as req
from .serializers import (
    CreateFolderSerializers,
    ListFolderSerializer,
    ListFolderDetailSerializer,
    FileUploadSerializer,
    ListFileDetailSerializer,
    ZipDownloadFileSerializer,
)

logger = logging.getLogger(__name__)

class FoldersView(BaseFeatureViewSet):

    model = Folder
    select_related_model = ("owner", "owner__user_profile")

    serializer_action_classes = {
        "create": CreateFolderSerializers,
        "list": ListFolderSerializer,
        "retrieve": ListFolderDetailSerializer,
        "update": None,
        "partial_update": None
    }

    success_create_message = "Successfully created folder"
    success_list_message = "List of folders"
    success_delete_message = "Successfully delete the folder"
    not_found_message = "No folder id found"
    success_detail_message = "Successfully found folder"
    success_bulk_delete_message = "Successfully deleted the folders"
    not_found_search = "No file found"

    item_to_search = ["folder_name", "files__file_name"]

    def get_queryset(self):
        qs = super().get_queryset()
        # Folder detail serializes its files; prefetch them with owners resolved
        if getattr(self, 'action', None) == 'retrieve':
            qs = qs.prefetch_related(
                Prefetch('files', queryset=File.objects.select_related('owner', 'owner__user_profile'))
            )
        if getattr(self, 'action', None) == 'list' and not self.request.query_params.get('search'):
            qs = qs.filter(parent__isnull=True)
        return qs


class FileViewSet(BaseFeatureViewSet):

    model = File
    select_related_model = ("owner", "owner__user_profile")

    serializer_action_classes = {
        "create": FileUploadSerializer,
        "list": ListFileDetailSerializer,
        "retrieve": ListFileDetailSerializer,
        "update": None,
        "partial_update": None
    }

    item_to_search = ["file_name"]

    success_create_message = "Successfully created file"
    success_delete_message = "Successfully delete the file"
    success_update_message = "Successfully update the file"
    success_detail_message = "Successfully found file"
    success_list_message = "List of file"
    not_found_message = "No file id found"
    not_found_search = "No file found"

class FileView(BaseFeatureView):

    model = File
    select_related_model = ("owner", "owner__user_profile")

    lookup_no_field = "id"

    create_serializer_class = FileUploadSerializer
    list_serializer_class = ListFileDetailSerializer
    detail_serializer_class = ListFileDetailSerializer

    success_create_message = "Successfully created file"
    success_list_message = "List of files"
    success_single_delete_message = "Successfully delete the file"
    not_found_message = "No file id found"
    success_detail_message = "Successfully found file"
    success_bulk_delete_message = "Successfully deleted the files"



class FileZipDownloadView(generics.CreateAPIView):

    permission_classes = [IsAuthenticated]
    error_message = "Unable to create zip file"

    def post(self, request, *args, **kwargs):
        if not request.data.get('ids'):
            return response_message_utils(
                message="No file ids provided",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = ZipDownloadFileSerializer(data=request.data)
        if not serializer.is_valid():
            return response_message_utils(
                message=extract_first_error_message(serializer.errors),
                status_code=status.HTTP_400_BAD_REQUEST
            )

        files = list(File.objects.filter(
            id__in=serializer.validated_data['ids'],
            public_id__isnull=False
        ))
        if not files:
            return response_message_utils(
                message="No files found for provided IDs",
                status_code=status.HTTP_404_NOT_FOUND
            )

        def zip_generator():
            with tempfile.SpooledTemporaryFile(max_size=10 * 1024 * 1024) as buffer:
                with zipfile.ZipFile(buffer, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
                    for file in files:
                        try:
                            file_url = CloudinaryImage(file.public_id).build_url(
                                resource_type=file.resource_type,
                                version=file.version,
                                secure=True,
                                sign_url=True
                            )

                            with req.get(file_url, stream=True, timeout=30) as r:
                                if r.status_code != 200:
                                    continue

                                name = os.path.basename(file.file_name)
                                with zf.open(name, 'w') as dest:
                                    for chunk in r.iter_content(1024 * 1024):
                                        if chunk:
                                            dest.write(chunk)
                        except Exception:
                            logger.exception("Failed to add file %s to zip", file.id)

                buffer.seek(0)
                while chunk := buffer.read(1024 * 1024):
                    yield chunk

        filename = f"files_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        response = StreamingHttpResponse(
            zip_generator(),
            content_type='application/zip'
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
