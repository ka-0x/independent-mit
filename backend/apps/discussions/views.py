from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.ai_faculty.handlers import agent_reply_for_thread
from apps.ai_faculty.models import AIAgent
from apps.identity.models import notify
from .models import DiscussionMessage, DiscussionThread, OfficeHourBooking, OfficeHourSlot


def is_staff_user(user):
    return user.has_role("administrator", "professor", "teaching_assistant", "grader", "laboratory_instructor", "academic_advisor")


class DiscussionMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = DiscussionMessage
        fields = ["id", "thread", "author", "author_name", "author_agent_slug", "is_ai_generated", "body", "citations", "is_accepted", "created_at"]
        read_only_fields = ["author", "author_name", "author_agent_slug", "is_ai_generated", "citations", "is_accepted"]


class DiscussionThreadSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)
    course_code = serializers.CharField(source="course.code", read_only=True)
    reply_count = serializers.SerializerMethodField()
    last_message_at = serializers.SerializerMethodField()
    messages = DiscussionMessageSerializer(many=True, read_only=True)

    class Meta:
        model = DiscussionThread
        fields = ["id", "course", "course_code", "author", "author_name", "title", "body", "category", "status", "linked_item", "views", "reply_count", "last_message_at", "messages", "created_at", "updated_at"]
        read_only_fields = ["author", "views"]

    def get_reply_count(self, obj):
        return obj.messages.count()

    def get_last_message_at(self, obj):
        last = obj.messages.order_by("-created_at").first()
        return last.created_at if last else None


class DiscussionThreadViewSet(viewsets.ModelViewSet):
    serializer_class = DiscussionThreadSerializer
    queryset = DiscussionThread.objects.select_related("course", "author").prefetch_related("messages").all()

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        if params.get("course"):
            qs = qs.filter(course_id=params["course"])
        if params.get("category"):
            qs = qs.filter(category=params["category"])
        if params.get("status"):
            qs = qs.filter(status=params["status"])
        if params.get("search"):
            from django.db.models import Q
            qs = qs.filter(Q(title__icontains=params["search"]) | Q(body__icontains=params["search"]))
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def perform_update(self, serializer):
        if serializer.instance.author_id != self.request.user.pk and not is_staff_user(self.request.user):
            raise PermissionDenied("Only the author or academic staff can edit this thread.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.author_id != self.request.user.pk and not is_staff_user(self.request.user):
            raise PermissionDenied("Only the author or academic staff can delete this thread.")
        instance.delete()

    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        DiscussionThread.objects.filter(pk=obj.pk).update(views=obj.views + 1)
        obj.views += 1
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        thread = self.get_object()
        if request.method == "GET":
            return Response(DiscussionMessageSerializer(thread.messages.all(), many=True).data)
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "Message is empty."}, status=400)
        message = DiscussionMessage.objects.create(thread=thread, author=request.user, author_name=request.user.display_name, body=body)
        created = [message]
        agent_slug = request.data.get("ask_agent")
        if agent_slug:
            agent = AIAgent.objects.filter(pk=agent_slug, is_enabled=True).first()
            if agent:
                reply_text, citations = agent_reply_for_thread(agent, thread, body, request.user)
                created.append(DiscussionMessage.objects.create(
                    thread=thread, author=None, author_name=agent.title, author_agent_slug=agent.slug,
                    is_ai_generated=True, body=reply_text, citations=citations,
                ))
        thread.save(update_fields=["updated_at"])
        return Response(DiscussionMessageSerializer(created, many=True).data, status=201)

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        thread = self.get_object()
        if thread.author_id != request.user.pk and not is_staff_user(request.user):
            raise PermissionDenied("Only the author or academic staff can change the thread status.")
        status_value = request.data.get("status")
        if status_value not in DiscussionThread.Status.values:
            raise ValidationError("Invalid status.")
        thread.status = status_value
        thread.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(thread).data)


class DiscussionMessageViewSet(viewsets.ModelViewSet):
    serializer_class = DiscussionMessageSerializer

    def get_queryset(self):
        return DiscussionMessage.objects.filter(thread_id=self.request.query_params.get("thread")) if self.request.query_params.get("thread") else DiscussionMessage.objects.all()

    def perform_create(self, serializer):
        serializer.save(author=self.request.user, author_name=self.request.user.display_name)

    def perform_update(self, serializer):
        if serializer.instance.author_id != self.request.user.pk:
            raise PermissionDenied("Only the author can edit a message.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.author_id != self.request.user.pk and not is_staff_user(self.request.user):
            raise PermissionDenied("Only the author or academic staff can delete a message.")
        instance.delete()

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        """Mark an explanation as accepted. Only the thread author or staff may accept."""
        message = self.get_object()
        thread = message.thread
        if thread.author_id != request.user.pk and not is_staff_user(request.user):
            raise PermissionDenied("Only the thread author or academic staff can accept an answer.")
        DiscussionMessage.objects.filter(thread=thread, is_accepted=True).update(is_accepted=False)
        message.is_accepted = True
        message.save(update_fields=["is_accepted"])
        thread.status = DiscussionThread.Status.RESOLVED
        thread.save(update_fields=["status", "updated_at"])
        if message.author and message.author_id != request.user.pk:
            notify(message.author, f"Your answer was accepted: {thread.title}", "", "discussion", f"/discussions/{thread.id}")
        return Response(self.get_serializer(message).data)


class OfficeHourSlotSerializer(serializers.ModelSerializer):
    course_code = serializers.CharField(source="course.code", read_only=True)
    bookings_count = serializers.SerializerMethodField()

    class Meta:
        model = OfficeHourSlot
        fields = ["id", "course", "course_code", "host_name", "host_agent_slug", "day_of_week", "start_time", "end_time", "location", "mode", "capacity", "notes", "bookings_count"]

    def get_bookings_count(self, obj):
        return obj.bookings.filter(status="booked").count()

    def validate(self, attrs):
        start = attrs.get("start_time") or getattr(self.instance, "start_time", None)
        end = attrs.get("end_time") or getattr(self.instance, "end_time", None)
        if start and end and end <= start:
            raise serializers.ValidationError({"end_time": "End time must be after start time."})
        return attrs


class OfficeHourSlotViewSet(viewsets.ModelViewSet):
    serializer_class = OfficeHourSlotSerializer
    queryset = OfficeHourSlot.objects.select_related("course").all()

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return super().get_permissions()
        return [__import__("apps.identity.permissions", fromlist=["IsAcademicStaff"]).IsAcademicStaff()]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("course"):
            qs = qs.filter(course_id=self.request.query_params["course"])
        return qs


class OfficeHourBookingSerializer(serializers.ModelSerializer):
    slot_detail = OfficeHourSlotSerializer(source="slot", read_only=True)
    course_code = serializers.CharField(source="slot.course.code", read_only=True)
    host_name = serializers.CharField(source="slot.host_name", read_only=True)

    class Meta:
        model = OfficeHourBooking
        fields = ["id", "slot", "slot_detail", "course_code", "host_name", "student", "starts_at", "topic", "notes", "status", "created_at"]
        read_only_fields = ["student", "created_at"]

    def validate(self, attrs):
        slot = attrs.get("slot") or getattr(self.instance, "slot", None)
        starts_at = attrs.get("starts_at") or getattr(self.instance, "starts_at", None)
        if slot and starts_at:
            if starts_at.weekday() != slot.day_of_week:
                raise serializers.ValidationError({"starts_at": f"This office hour is held on {['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'][slot.day_of_week]}."})
            if not (slot.start_time <= starts_at.time() < slot.end_time):
                raise serializers.ValidationError({"starts_at": f"Choose a time between {slot.start_time} and {slot.end_time}."})
            active = slot.bookings.filter(status="booked").count()
            if active >= slot.capacity and not getattr(self.instance, "pk", None):
                raise serializers.ValidationError({"slot": "This office hour is fully booked."})
            request = self.context.get("request")
            student = getattr(request, "user", None)
            if student is not None and student.is_authenticated:
                duplicate = OfficeHourBooking.objects.filter(slot=slot, student=student, starts_at=starts_at)
                if self.instance is not None:
                    duplicate = duplicate.exclude(pk=self.instance.pk)
                if duplicate.exists():
                    raise serializers.ValidationError({"starts_at": "You already have a booking for this office-hour slot at this time."})
        return attrs


class OfficeHourBookingViewSet(viewsets.ModelViewSet):
    serializer_class = OfficeHourBookingSerializer

    def get_queryset(self):
        qs = OfficeHourBooking.objects.select_related("slot__course", "student")
        if self.request.user.has_role("administrator", "professor", "teaching_assistant", "academic_advisor"):
            return qs
        return qs.filter(student=self.request.user)

    def perform_create(self, serializer):
        booking = serializer.save(student=self.request.user)
        notify(self.request.user, f"Office hour booked: {booking.slot.course.code}", f"{booking.starts_at:%Y-%m-%d %H:%M} with {booking.slot.host_name}. Topic: {booking.topic}", "office_hours", "/office-hours")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        booking = self.get_object()
        if booking.student_id != request.user.pk and not is_staff_user(request.user):
            raise PermissionDenied("You can only cancel your own booking.")
        booking.status = OfficeHourBooking.Status.CANCELLED
        booking.save(update_fields=["status"])
        return Response(self.get_serializer(booking).data)
