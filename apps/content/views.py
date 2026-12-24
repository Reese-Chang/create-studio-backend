import logging
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from drf_spectacular.utils import extend_schema
from apps.common.serializers import ErrorResponseSerializer
from apps.common.services.revalidation import send_revalidation_request
from .models import AboutItem, ServiceItem, WorkItem, ReviewItem, FaqItem
from .serializers import (
    AdminAboutItemSerializer,
    ReorderAboutItemsSerializer,
    PublicAboutItemSerializer,
    AdminServiceItemSerializer,
    ReorderServiceItemsSerializer,
    PublicServiceItemSerializer,
    AdminWorkItemSerializer,
    ReorderWorkItemsSerializer,
    PublicWorkItemSerializer,
    AdminReviewItemSerializer,
    ReorderReviewItemsSerializer,
    PublicReviewItemSerializer,
    AdminFaqItemSerializer,
    ReorderFaqItemsSerializer,
    PublicFaqItemSerializer,
)

logger = logging.getLogger(__name__)


class AdminAboutViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin About Items (/api/admin/about).
    """
    queryset = AboutItem.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminAboutItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["about"]))
        logger.info("Admin created about item: %s (id: %s)", instance.title, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["about"]))
        logger.info("Admin updated about item: %s (id: %s)", instance.title, instance.id)

    def perform_destroy(self, instance):
        item_id = instance.id
        title = instance.title
        with transaction.atomic():
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["about"]))
        logger.info("Admin deleted about item: %s (id: %s)", title, item_id)

    @extend_schema(
        summary="Reorder About Items",
        request=ReorderAboutItemsSerializer,
        responses={
            200: AdminAboutItemSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin About"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderAboutItemsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = serializer.validated_data["ids"]
        items_dict = {item.id: item for item in AboutItem.objects.filter(id__in=item_ids)}

        if len(items_dict) != len(item_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分項目 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, item_id in enumerate(item_ids):
                item = items_dict[item_id]
                item.sort_order = index
                item.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["about"]))

        updated_items = AboutItem.objects.all().order_by("sort_order", "created_at")
        return Response(AdminAboutItemSerializer(updated_items, many=True).data, status=status.HTTP_200_OK)


class PublicAboutListView(APIView):
    """
    Public API for active about items (/api/public/about).
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active about items for frontend site",
        responses={
            200: PublicAboutItemSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        items = AboutItem.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicAboutItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminServiceViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin Service Items (/api/admin/services).
    """
    queryset = ServiceItem.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminServiceItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["services"]))
        logger.info("Admin created service item: %s (id: %s)", instance.name, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["services"]))
        logger.info("Admin updated service item: %s (id: %s)", instance.name, instance.id)

    def perform_destroy(self, instance):
        item_id = instance.id
        name = instance.name
        with transaction.atomic():
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["services"]))
        logger.info("Admin deleted service item: %s (id: %s)", name, item_id)

    @extend_schema(
        summary="Reorder Service Items",
        request=ReorderServiceItemsSerializer,
        responses={
            200: AdminServiceItemSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin Services"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderServiceItemsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = serializer.validated_data["ids"]
        items_dict = {item.id: item for item in ServiceItem.objects.filter(id__in=item_ids)}

        if len(items_dict) != len(item_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分服務項目 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, item_id in enumerate(item_ids):
                item = items_dict[item_id]
                item.sort_order = index
                item.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["services"]))

        updated_items = ServiceItem.objects.all().order_by("sort_order", "created_at")
        return Response(AdminServiceItemSerializer(updated_items, many=True).data, status=status.HTTP_200_OK)


class PublicServiceListView(APIView):
    """
    Public API for active service items (/api/public/services).
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active services for frontend site",
        responses={
            200: PublicServiceItemSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        items = ServiceItem.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicServiceItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminWorkViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin Work Items (/api/admin/works).
    """
    queryset = WorkItem.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminWorkItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["works"]))
        logger.info("Admin created work item: %s (id: %s)", instance.title, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["works"]))
        logger.info("Admin updated work item: %s (id: %s)", instance.title, instance.id)

    def perform_destroy(self, instance):
        with transaction.atomic():
            item_id = instance.id
            item_title = instance.title
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["works"]))
        logger.info("Admin deleted work item: %s (id: %s)", item_title, item_id)

    @extend_schema(
        summary="Reorder Work Items",
        request=ReorderWorkItemsSerializer,
        responses={
            200: AdminWorkItemSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin Works"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderWorkItemsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = serializer.validated_data["ids"]
        items_dict = {item.id: item for item in WorkItem.objects.filter(id__in=item_ids)}

        if len(items_dict) != len(item_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分作品項目 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, item_id in enumerate(item_ids):
                item = items_dict[item_id]
                item.sort_order = index
                item.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["works"]))

        updated_items = WorkItem.objects.all().order_by("sort_order", "created_at")
        return Response(AdminWorkItemSerializer(updated_items, many=True).data, status=status.HTTP_200_OK)


class PublicWorkListView(APIView):
    """
    Public API for active work items (/api/public/works).
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active works for frontend site",
        responses={
            200: PublicWorkItemSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        items = WorkItem.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicWorkItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminReviewViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin Review Items (/api/admin/reviews).
    """
    queryset = ReviewItem.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminReviewItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["reviews"]))
        logger.info("Admin created review item: %s (id: %s)", instance.title, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["reviews"]))
        logger.info("Admin updated review item: %s (id: %s)", instance.title, instance.id)

    def perform_destroy(self, instance):
        with transaction.atomic():
            item_id = instance.id
            item_title = instance.title
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["reviews"]))
        logger.info("Admin deleted review item: %s (id: %s)", item_title, item_id)

    @extend_schema(
        summary="Reorder Review Items",
        request=ReorderReviewItemsSerializer,
        responses={
            200: AdminReviewItemSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin Reviews"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderReviewItemsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = serializer.validated_data["ids"]
        items_dict = {item.id: item for item in ReviewItem.objects.filter(id__in=item_ids)}

        if len(items_dict) != len(item_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分評價項目 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, item_id in enumerate(item_ids):
                item = items_dict[item_id]
                item.sort_order = index
                item.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["reviews"]))

        updated_items = ReviewItem.objects.all().order_by("sort_order", "created_at")
        return Response(AdminReviewItemSerializer(updated_items, many=True).data, status=status.HTTP_200_OK)


class PublicReviewListView(APIView):
    """
    Public API for active review items (/api/public/reviews).
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active reviews for frontend site",
        responses={
            200: PublicReviewItemSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        items = ReviewItem.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicReviewItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class AdminFaqViewSet(viewsets.ModelViewSet):
    """
    CRUD ViewSet for Admin Faq Items (/api/admin/faq).
    """
    queryset = FaqItem.objects.all().order_by("sort_order", "created_at")
    serializer_class = AdminFaqItemSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def perform_create(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["faq"]))
        logger.info("Admin created faq item: %s (id: %s)", instance.question, instance.id)

    def perform_update(self, serializer):
        with transaction.atomic():
            instance = serializer.save()
            transaction.on_commit(lambda: send_revalidation_request(["faq"]))
        logger.info("Admin updated faq item: %s (id: %s)", instance.question, instance.id)

    def perform_destroy(self, instance):
        with transaction.atomic():
            item_id = instance.id
            item_q = instance.question
            instance.delete()
            transaction.on_commit(lambda: send_revalidation_request(["faq"]))
        logger.info("Admin deleted faq item: %s (id: %s)", item_q, item_id)

    @extend_schema(
        summary="Reorder Faq Items",
        request=ReorderFaqItemsSerializer,
        responses={
            200: AdminFaqItemSerializer(many=True),
            400: ErrorResponseSerializer,
        },
        tags=["Admin FAQ"],
    )
    @action(detail=False, methods=["post"], url_path="reorder")
    def reorder(self, request):
        serializer = ReorderFaqItemsSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "error_code": "validation_error",
                    "message": "排序資料格式有誤",
                    "fields": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        item_ids = serializer.validated_data["ids"]
        items_dict = {item.id: item for item in FaqItem.objects.filter(id__in=item_ids)}

        if len(items_dict) != len(item_ids):
            return Response(
                {
                    "error_code": "not_found",
                    "message": "部分問題項目 ID 不存在，無法完成排序",
                    "fields": {},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            for index, item_id in enumerate(item_ids):
                item = items_dict[item_id]
                item.sort_order = index
                item.save(update_fields=["sort_order"])

            transaction.on_commit(lambda: send_revalidation_request(["faq"]))

        updated_items = FaqItem.objects.all().order_by("sort_order", "created_at")
        return Response(AdminFaqItemSerializer(updated_items, many=True).data, status=status.HTTP_200_OK)


class PublicFaqListView(APIView):
    """
    Public API for active faq items (/api/public/faq).
    Called Server-to-Server from Next.js with X-Internal-Token.
    """
    authentication_classes = []
    permission_classes = []

    @extend_schema(
        summary="List active faqs for frontend site",
        responses={
            200: PublicFaqItemSerializer(many=True),
            401: ErrorResponseSerializer,
        },
        tags=["Public Content"],
    )
    def get(self, request):
        items = FaqItem.objects.filter(is_active=True).order_by("sort_order", "created_at")
        serializer = PublicFaqItemSerializer(items, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

