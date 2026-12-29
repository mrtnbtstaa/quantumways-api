import os
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from django.http import Http404
from django.test import SimpleTestCase, override_settings
from PIL import Image
from rest_framework.exceptions import (
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.test import APIRequestFactory, force_authenticate

from authentication_app.views import ForgotPasswordView
from permission_app.views import AssignUserBasedPermissionsView
from quantumways.custom_exception_handler import custom_exception_handler
from quantumways.database_export_view import DatabaseExportDownloadView
from quantumways.base_comment_view import BaseCommentView
from quantumways.base_feature_view import BaseFeatureView
from quantumways.base_serializer.base_feature_view_set import BaseFeatureViewSet
from quantumways.base_serializer.bulk_delete_mixins import BulkDeleteMixin
from quantumways.filter import CustomDateCreatedFilter
from quantumways.permissions import IsAdmin
from quantumways.utils import (
    Base64ImageField,
    CustomDecimalField,
    format_list_field,
    parse_char_list_string,
    split_ids_and_slugs,
    str_to_bool,
)
from authentication_app.models import User
from storage_app.models import File
from storage_app.serializers import ListFileDetailSerializer
from storage_app.views import FileZipDownloadView, FoldersView

POSTGRES_DB = {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": "quantumways_db",
    "USER": "quantumways_db_owner",
    "PASSWORD": "secret",
    "HOST": "ep-test-pooler.ap-southeast-1.aws.neon.tech",
    "PORT": "5432",
    "OPTIONS": {"sslmode": "require", "channel_binding": "require"},
}


class DatabaseExportDownloadTests(SimpleTestCase):

    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = SimpleNamespace(
            is_authenticated=True,
            user_role=SimpleNamespace(role="admin"),
        )

    def download(self, user=None):
        request = self.factory.get("/api/database/export/download")
        if user:
            force_authenticate(request, user=user)
        return DatabaseExportDownloadView.as_view()(request)

    def test_requires_authentication(self):
        self.assertIn(self.download().status_code, (401, 403))

    def test_rejects_non_admin(self):
        user = SimpleNamespace(
            is_authenticated=True,
            user_role=SimpleNamespace(role="user"),
        )
        self.assertEqual(self.download(user).status_code, 403)

    @override_settings(DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
    def test_rejects_non_postgres_database(self):
        self.assertEqual(self.download(self.user).status_code, 400)

    @override_settings(DATABASES={"default": POSTGRES_DB})
    @patch.dict(os.environ, {"PG_DUMP_PATH": ""})
    @patch("quantumways.database_export_view.shutil.which", return_value=None)
    def test_missing_pg_dump(self, _which):
        self.assertEqual(self.download(self.user).status_code, 500)

    @override_settings(DATABASES={"default": POSTGRES_DB})
    @patch.dict(os.environ, {"PG_DUMP_PATH": ""})
    @patch("quantumways.database_export_view.shutil.which", return_value="pg_dump")
    @patch("quantumways.database_export_view.subprocess.run")
    def test_download_streams_dump_and_removes_temp_file(self, run, _which):
        paths, commands, envs = [], [], []

        def fake_run(command, **kwargs):
            path = command[command.index("--file") + 1]
            with open(path, "wb") as dump:
                dump.write(b"-- dump\n")
            paths.append(path)
            commands.append(command)
            envs.append(kwargs["env"])
            return SimpleNamespace(returncode=0, stderr="")

        run.side_effect = fake_run
        response = self.download(self.user)
        body = b"".join(response.streaming_content)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body, b"-- dump\n")
        self.assertIn('attachment; filename="quantumways_db_', response["Content-Disposition"])
        self.assertNotIn("secret", " ".join(commands[0]))
        self.assertEqual(envs[0]["PGPASSWORD"], "secret")
        self.assertEqual(envs[0]["PGSSLMODE"], "require")
        self.assertEqual(envs[0]["PGHOST"], "ep-test.ap-southeast-1.aws.neon.tech")
        self.assertFalse(os.path.exists(paths[0]))


class SharedValidationTests(SimpleTestCase):

    def test_roleless_user_is_denied(self):
        request = SimpleNamespace(
            user=SimpleNamespace(is_authenticated=True, user_role=None)
        )
        self.assertFalse(IsAdmin().has_permission(request, None))

    def test_custom_decimal_field_handles_blank(self):
        field = CustomDecimalField(
            max_digits=10,
            decimal_places=2,
            blank_message="Amount cannot be blank",
        )

        with self.assertRaises(ValidationError) as error:
            field.run_validation("")

        self.assertEqual(error.exception.detail[0], "Amount cannot be blank")

    def test_date_filter_uses_declared_field(self):
        class FakeQuerySet:
            def filter(self, **kwargs):
                self.kwargs = kwargs
                return self

        queryset = FakeQuerySet()
        CustomDateCreatedFilter(field_name="last_active").filter(queryset, "last_day")

        self.assertIn("last_active__date", queryset.kwargs)

    def test_split_ids_and_slugs_handles_empty_and_scalar(self):
        self.assertEqual(split_ids_and_slugs(None), ([], []))
        self.assertEqual(split_ids_and_slugs("ABC-1"), ([], ["ABC-1"]))

    def test_shared_list_helpers(self):
        self.assertEqual(format_list_field(["a", "b"]), "A, B")
        self.assertEqual(format_list_field([]), "N/A")
        self.assertEqual(parse_char_list_string("repair"), "REPAIR")
        self.assertTrue(str_to_bool("TRUE"))
        self.assertFalse(str_to_bool("No"))

    def test_base64_image_rejects_non_cloudinary_url(self):
        with self.assertRaises(ValidationError):
            Base64ImageField().to_internal_value("https://example.com/image.png")

    def test_base64_image_accepts_cloudinary_url(self):
        buffer = BytesIO()
        Image.new("RGB", (1, 1)).save(buffer, format="PNG")
        png = buffer.getvalue()

        class FakeResponse:
            status_code = 200

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def iter_content(self, chunk_size):
                yield png

        with patch("quantumways.utils.requests.get", return_value=FakeResponse()):
            result = Base64ImageField().to_internal_value(
                "https://res.cloudinary.com/demo/image/upload/signature.png"
            )

        self.assertEqual(result.name.rsplit(".", 1)[-1], "png")

    def test_file_size_stays_in_bytes(self):
        owner = User(first_name="A", last_name="B")
        file = File(
            file_name="a.pdf",
            url="https://res.cloudinary.com/demo/a.pdf",
            file_size=500,
            mime_type="application/pdf",
            owner=owner,
        )

        with patch("storage_app.serializers.get_uploaded_by", return_value=None):
            data = ListFileDetailSerializer(file).data

        self.assertEqual(data["file_size"], "500.00 bytes")

    def test_detail_view_uses_custom_lookup(self):
        class DetailView(BaseFeatureView):
            lookup_url_kwarg = "custom_id"
            detail_serializer_class = object
            success_detail_message = "ok"

        view = DetailView()
        view.request = SimpleNamespace(method="GET", query_params={"search": "unrelated"})
        view.get_object = lambda: object()
        view.get_serializer = lambda instance: SimpleNamespace(data={"id": "abc"})

        response = view.get(view.request, custom_id="abc")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"], {"id": "abc"})

    def test_viewset_search_only_applies_to_list(self):
        class FakeQuerySet:
            def __init__(self):
                self.filtered = False

            def order_by(self, *args):
                return self

            def filter(self, *args, **kwargs):
                self.filtered = True
                return self

        class SearchView(BaseFeatureViewSet):
            item_to_search = ["name"]

        view = SearchView()
        view.request = SimpleNamespace(query_params={"search": "abc"})
        view.base_get_queryset = FakeQuerySet

        view.action = "retrieve"
        self.assertFalse(view.get_queryset().filtered)

        view.action = "list"
        self.assertTrue(view.get_queryset().filtered)

    def test_folder_retrieve_is_not_restricted_to_top_level(self):
        class FakeQuerySet:
            def __init__(self):
                self.filters = []

            def filter(self, **kwargs):
                self.filters.append(kwargs)
                return self

            def prefetch_related(self, *args):
                return self

        view = FoldersView()
        view.action = "retrieve"
        view.request = SimpleNamespace(query_params={})
        queryset = FakeQuerySet()

        with patch.object(BaseFeatureViewSet, "get_queryset", return_value=queryset):
            self.assertIs(view.get_queryset(), queryset)

        self.assertEqual(queryset.filters, [])

    def test_bulk_delete_uses_url_kwarg(self):
        seen = {}

        class FakeModel:
            class objects:
                @staticmethod
                def filter(**kwargs):
                    seen.update(kwargs)
                    return SimpleNamespace(first=lambda: object())

        class DummyView(BulkDeleteMixin):
            model = FakeModel
            lookup_field = "id"
            lookup_url_kwarg = "custom_id"
            delete_activity_type_message = None
            delete_activity_changes_message = None

            def perform_destroy(self, instance):
                self.destroyed = instance

        view = DummyView()
        response = view.destroy(None, custom_id="abc")

        self.assertEqual(seen, {"id": "abc"})
        self.assertEqual(response.status_code, 200)


class CustomExceptionHandlerTests(SimpleTestCase):

    def test_validation_list_is_flattened_to_message(self):
        response = custom_exception_handler(ValidationError(["Invalid value"]), {"view": None})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "Invalid value"})

    def test_validation_string_field_is_flattened_to_message(self):
        response = custom_exception_handler(
            ValidationError({"error": "Invalid value"}), {"view": SimpleNamespace()}
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "Invalid value"})

    def test_nested_validation_error_is_flattened_to_message(self):
        response = custom_exception_handler(
            ValidationError({"items": [{"name": ["required"]}]}),
            {"view": SimpleNamespace()},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "required"})

    def test_multi_error_field_uses_first_message(self):
        response = custom_exception_handler(
            ValidationError({"name": ["required", "too short"]}),
            {"view": SimpleNamespace()},
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "required"})

    def test_permission_errors_keep_detail_shape(self):
        response = custom_exception_handler(PermissionDenied(), {"view": SimpleNamespace()})

        self.assertEqual(response.status_code, 403)
        self.assertIn("detail", response.data)

    def test_throttled_keeps_retry_after_header(self):
        response = custom_exception_handler(Throttled(wait=30), {"view": SimpleNamespace()})

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "30")
        self.assertEqual(
            response.data,
            {"message": "You are sending too many requests. Please try again later."},
        )

    def test_not_found_uses_message(self):
        response = custom_exception_handler(NotFound("No user found"), {"view": SimpleNamespace()})

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"message": "No user found"})

    def test_http404_uses_view_not_found_message(self):
        view = SimpleNamespace(not_found_message="No file id found")
        response = custom_exception_handler(Http404("missing"), {"view": view})

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"message": "No file id found"})

    def test_auth_errors_keep_detail_shape(self):
        response = custom_exception_handler(NotAuthenticated(), {"view": SimpleNamespace()})

        self.assertEqual(response.status_code, 401)
        self.assertIn("detail", response.data)

    def test_unhandled_exception_uses_view_error_message(self):
        view = SimpleNamespace(error_message="Export failed")

        with self.assertLogs("quantumways.custom_exception_handler", level="ERROR"):
            response = custom_exception_handler(ValueError("boom"), {"view": view})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data, {"message": "Export failed"})

    def test_unhandled_exception_uses_default_message(self):
        with self.assertLogs("quantumways.custom_exception_handler", level="ERROR"):
            response = custom_exception_handler(ValueError("boom"), {"view": None})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.data,
            {"message": "Something went wrong while processing your request"},
        )


class ManualErrorResponseTests(SimpleTestCase):

    def test_invalid_bulk_delete_ids_return_400(self):
        response = BaseFeatureView().delete(
            SimpleNamespace(data={"ids_or_no": "not-a-list"})
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "ids_or_no` must be a non-empty list."})

    def test_comment_get_missing_parent_returns_404(self):
        class CommentView(BaseCommentView):
            def get_queryset(self):
                raise Http404("missing")

        response = CommentView().get(SimpleNamespace())

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data, {"message": "No object id found"})

    def test_permission_validation_returns_message_string(self):
        class FakeSerializer:
            errors = {"field": ["invalid"]}

            def is_valid(self):
                return False

        view = AssignUserBasedPermissionsView()
        view.get_serializer = lambda **kwargs: FakeSerializer()

        with patch("permission_app.views.User.objects.filter") as user_filter:
            user_filter.return_value.first.return_value = object()
            response = view.post(
                SimpleNamespace(data={}),
                user_id="00000000-0000-0000-0000-000000000000",
            )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "invalid"})


class ForgotPasswordInputTests(SimpleTestCase):

    def test_missing_or_blank_email_raises_validation_error(self):
        for data in ({}, {"email": "   "}):
            with self.subTest(data=data):
                view = ForgotPasswordView()
                view.request = SimpleNamespace(data=data)

                with self.assertRaises(ValidationError):
                    view.get_object()


class FileZipDownloadTests(SimpleTestCase):

    def test_requires_authentication(self):
        request = APIRequestFactory().post("/api/storage/files/zip/", {})
        response = FileZipDownloadView.as_view()(request)
        self.assertIn(response.status_code, (401, 403))

    def test_rejects_invalid_ids(self):
        request = APIRequestFactory().post(
            "/api/storage/files/download-zip/",
            {"ids": ["not-a-uuid"]},
            format="json",
        )
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True))

        response = FileZipDownloadView.as_view()(request)

        self.assertEqual(response.status_code, 400)
