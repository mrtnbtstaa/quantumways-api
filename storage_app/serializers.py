from rest_framework import serializers
from .models import Folder, File
from quantumways.utils import raise_validation
from django.core.validators import FileExtensionValidator
import os
import mimetypes
import cloudinary.uploader
import re
import uuid
from django.core.exceptions import ObjectDoesNotExist

# ALLOWED MIMETYPES
ALLOWED_MIME_TYPES = [
    # PDF
    "application/pdf",
    # Images
    "image/png",
    "image/jpeg",
    # Word
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    # Excel
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
]

def get_uploaded_by(user):
    if not user:
        return None

    profile_image = None

    try:
        user_profile = user.user_profile
        picture = getattr(user_profile, "picture", None)

        if picture:
            profile_image = picture.url

    except ObjectDoesNotExist:
        pass

    return {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "profile_image": profile_image,
    }

class CreateFolderSerializers(serializers.ModelSerializer):

    folder_name = serializers.CharField(
        error_messages={
            "required": "Folder name is required",
            "blank": "Folder name cannot be blank",
            "null": "Folder name cannot be null"
        }
    )
    folder_id = serializers.UUIDField(required=False, allow_null=True)


    def validate(self, attrs):

        folder_name = attrs["folder_name"]
        folder_id = attrs.get("folder_id", None)  # this represents the parent folder id

        parent = None

        if folder_id:
            try:
                parent = Folder.objects.get(id=folder_id)
            except Folder.DoesNotExist:
                raise_validation("The specified parent folder does not exist.")

        if Folder.objects.filter(folder_name__iexact=folder_name, parent=parent).exists():
            raise_validation(f"This destination already contains a folder named '{folder_name}'")

        return attrs

    class Meta:
        model = Folder
        fields = ['folder_name', 'folder_id']

    def create(self, validated_data):

        user = self.context.get('user')
        folder_id = validated_data.pop('folder_id', None)
        parent = Folder.objects.get(id=folder_id) if folder_id else None

        return Folder.objects.create(
            folder_name=validated_data['folder_name'],
            owner=user,
            parent=parent
        )
    

class ListFolderSerializer(serializers.ModelSerializer):

    folder_id = serializers.UUIDField(source='id')

    class Meta:
        model = Folder
        fields = ['folder_id', 'folder_name', 'owner']


    def to_representation(self, instance):

        data = super().to_representation(instance)

        data.pop('owner')
        data["uploaded_by"] = get_uploaded_by(instance.owner)

        return data


def get_file_type(obj):
    guessed_ext = mimetypes.guess_extension(getattr(obj, 'mime_type', None)) or ""

    return guessed_ext.lstrip(".")


def humanize_file_size(size_in_bytes):
    size = size_in_bytes

    for unit in ['bytes', 'KB', 'MB']:
        if size < 1024:
            return f"{size:.2f} {unit}"
        size /= 1024

    return f"{size:.2f} GB"


# Nested inside folder detail responses (no "uploaded_by")
class FolderFileDetailSerializer(serializers.ModelSerializer):

    file_id = serializers.UUIDField(source='id')
    file_type = serializers.SerializerMethodField()
    file_url = serializers.URLField(source='url')

    def get_file_type(self, obj):
        return get_file_type(obj)

    class Meta:
        model = File
        fields = ['file_id', 'file_name', 'created_at', 'file_type', 'file_size', 'file_url']

    def to_representation(self, instance):

        data = super().to_representation(instance)

        data["file_size"] = humanize_file_size(data.pop('file_size'))

        return data


class ListFileDetailSerializer(serializers.ModelSerializer):

    file_type = serializers.SerializerMethodField()
    file_url = serializers.URLField(source='url')
    file_id = serializers.UUIDField(source='id')

    def get_file_type(self, obj):
        return get_file_type(obj)

    def to_representation(self, instance):

        data = super().to_representation(instance)

        data["file_size"] = humanize_file_size(data.pop('file_size'))

        data["uploaded_by"] = get_uploaded_by(instance.owner)

        return data

    class Meta:
        model = File
        fields = ['file_id', 'file_name', 'file_url', 'file_type', 'file_size', 'created_at']


class ListSubFolderSerializer(serializers.ModelSerializer):

    folder_id = serializers.UUIDField(source="id")
    uploaded_by = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = ['folder_id', 'folder_name', 'owner', 'uploaded_by']

    def get_uploaded_by(self, obj):
        return get_uploaded_by(obj.owner)


class ListFolderDetailSerializer(serializers.ModelSerializer):

    folder_id = serializers.UUIDField(source="id")
    files = FolderFileDetailSerializer(many=True)
    sub_folder = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = [
            "folder_id",
            "folder_name",
            "sub_folder",
            "files",
            "owner",
        ]


    @staticmethod
    def get_previous_folders(folder):
        previous_folders = []
        current = folder

        while current:
            previous_folders.append({
                "folder_name": current.folder_name,
                "folder_id": current.id,
            })

            current = current.parent

        return list(reversed(previous_folders))

    def get_sub_folder(self, obj):
        sub_folders = obj.subfolders.select_related('owner', 'owner__user_profile')
        return ListSubFolderSerializer(
            sub_folders,
            many=True,
            context=self.context,
        ).data

    def to_representation(self, instance):
        data = super().to_representation(instance)

        uploaded_by = get_uploaded_by(instance.owner)

        data["uploaded_by"] = uploaded_by
        data["previous"] = self.get_previous_folders(instance)

        return data




class FileUploadSerializer(serializers.Serializer):

    files = serializers.ListField(
        child=serializers.FileField(
            validators=[
                FileExtensionValidator(
                    allowed_extensions=['jpg', 'png', 'pdf', 'excel', 'docx', 'xlsx'],
                    message="Only JPG, PNG, PDF, EXCEL, DOCX, XLSX files are allowed"
                )
            ]
        ),
        allow_empty=False,
        error_messages={
            "blank": "File cannot be blank",
            "required": "File is required",
            "invalid": "Invalid file format"
        }
    )

    folder_id = serializers.UUIDField(required=False, allow_null=True)

    # paths = serializers.ListField(child=serializers.CharField(), required=False, allow_null=True)

    def get_or_create_folder_from_path(self, relative_path, owner, parent_folder=None):
        
        parts = relative_path.strip('/').split('/')
        folder = parent_folder
        for part in parts:
            if part:
                folder, _ = Folder.objects.get_or_create(
                    folder_name=part,
                    parent=folder,
                    owner=owner
                )
        return folder

    def validate_files(self, files):

        for file_obj in files:
            mime_type = file_obj.content_type

            if file_obj.size > 3 * 1024 * 1024:
                raise_validation("File size exceeds the allowed limit of 3 MB. Please choose a smaller file")

            if mime_type not in ALLOWED_MIME_TYPES:
                raise_validation(f"Unsupported file type: {mime_type}")

        return files
    
    def create(self, validated_data):

        files = validated_data['files']
        folder_id = validated_data.get("folder_id")
      
        user = self.context.get('user')

        parent_folder = None
        if folder_id:
            try:
                parent_folder = Folder.objects.get(id=folder_id)
            except Folder.DoesNotExist:
                pass
            

        results = []
        
        for file_obj in files:
            try:
                
                relative_path = getattr(file_obj, 'webkitRelativePath', file_obj.name)
                folder_path = os.path.dirname(relative_path)
                folder_instance = self.get_or_create_folder_from_path(folder_path, owner=user, parent_folder=parent_folder) if folder_path else parent_folder

                mime_type = file_obj.content_type or mimetypes.guess_type(file_obj.name)[0]
                resource_type = "image" if mime_type and mime_type.startswith("image/") else "raw"
                name, ext = os.path.splitext(file_obj.name)
                safe_name = f"{re.sub(r'[^A-Za-z0-9_\-]', '_', name)}_{uuid.uuid4()}"
                file_format = None

                # Reset file pointer
                if hasattr(file_obj, 'seek'):
                    file_obj.seek(0)

                if ext.lower() == ".pdf":
                    file_format = ext.lstrip('.').lower()

                # Include extension in public_id for raw files
                public_id = f"{safe_name}{ext}" if file_format else safe_name
                # public_id = f"{folder_path.replace(os.sep, '_')}_{safe_name}{ext}" if folder_path else f"{safe_name}{ext}"

                cloudinary_folder = f"files/{folder_path.replace(os.sep, '/')}" if folder_path else "files"
                # Upload to cloudinary
                upload_result = cloudinary.uploader.upload(
                    file_obj,
                    folder=cloudinary_folder,
                    resource_type=resource_type,
                    type="upload",
                    public_id=public_id,
                    unique_filename=True
                )
                

                instance = File.objects.create(
                    file_name=file_obj.name,
                    public_id=upload_result["public_id"],
                    resource_type=upload_result["resource_type"],
                    version=upload_result["version"],
                    file_format=file_format,
                    url=upload_result["secure_url"],
                    folder=folder_instance,
                    owner=user,
                    file_size=file_obj.size,
                    mime_type=file_obj.content_type
                )
                results.append(instance)
            except Exception as e:
                results.append({"name": file_obj.name, "error": str(e), "status": "failed"})

        return results


class ZipDownloadFileSerializer(serializers.Serializer):

    ids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False
    )