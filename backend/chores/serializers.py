from datetime import datetime, time

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from .household_bridge import format_member_dict
from .models import Chore, ChoreAssignment, ChoreSwapRequest
from .services import get_next_assignee_preview

User = get_user_model()


def _serialize_user(user, member_map: dict[int, dict]) -> dict | None:
    if user is None:
        return None
    if user.id in member_map:
        return member_map[user.id]
    return format_member_dict(user, 0)


class ChoreSwapRequestSerializer(serializers.ModelSerializer):
    chore_id = serializers.IntegerField(source='assignment.chore_id', read_only=True)
    chore_title = serializers.CharField(source='assignment.chore.title', read_only=True)
    assignment_due_at = serializers.DateTimeField(source='assignment.due_at', read_only=True)
    requested_by = serializers.SerializerMethodField()
    target_user = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = ChoreSwapRequest
        fields = [
            'id',
            'assignment',
            'chore_id',
            'chore_title',
            'assignment_due_at',
            'requested_by',
            'target_user',
            'message',
            'status',
            'status_display',
            'created_at',
            'resolved_at',
        ]

    def get_requested_by(self, obj):
        member_map = self.context.get('member_map', {})
        return _serialize_user(obj.requested_by, member_map)

    def get_target_user(self, obj):
        member_map = self.context.get('member_map', {})
        return _serialize_user(obj.target_user, member_map)


class ChoreAssignmentSerializer(serializers.ModelSerializer):
    chore_id = serializers.IntegerField(source='chore.id', read_only=True)
    chore_title = serializers.CharField(source='chore.title', read_only=True)
    recurrence = serializers.CharField(source='chore.recurrence', read_only=True)
    recurrence_display = serializers.CharField(
        source='chore.get_recurrence_display', read_only=True
    )
    assigned_to = serializers.SerializerMethodField()
    completed_by = serializers.SerializerMethodField()
    display_status = serializers.CharField(read_only=True)
    is_overdue = serializers.BooleanField(read_only=True)
    is_due_soon = serializers.BooleanField(read_only=True)
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = ChoreAssignment
        fields = [
            'id',
            'chore_id',
            'chore_title',
            'recurrence',
            'recurrence_display',
            'assigned_to',
            'rotation_index',
            'due_at',
            'status',
            'display_status',
            'is_overdue',
            'is_due_soon',
            'is_mine',
            'completed_at',
            'completed_by',
            'note',
        ]

    def get_assigned_to(self, obj):
        member_map = self.context.get('member_map', {})
        return _serialize_user(obj.assigned_to, member_map)

    def get_completed_by(self, obj):
        member_map = self.context.get('member_map', {})
        return _serialize_user(obj.completed_by, member_map)

    def get_is_mine(self, obj):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        return obj.assigned_to_id == request.user.id


class ChoreSerializer(serializers.ModelSerializer):
    recurrence_display = serializers.CharField(
        source='get_recurrence_display', read_only=True
    )
    participants = serializers.SerializerMethodField()
    current_assignment = serializers.SerializerMethodField()
    next_assignee = serializers.SerializerMethodField()
    pending_swap = serializers.SerializerMethodField()

    class Meta:
        model = Chore
        fields = [
            'id',
            'household_id',
            'title',
            'description',
            'recurrence',
            'recurrence_display',
            'start_due_at',
            'is_active',
            'auto_include_new_members',
            'participants',
            'current_assignment',
            'next_assignee',
            'pending_swap',
            'created_at',
            'updated_at',
        ]

    def get_participants(self, obj):
        member_map = self.context.get('member_map', {})
        return [
            {
                'position': p.position,
                **_serialize_user(p.user, member_map),
            }
            for p in obj.get_active_participants()
        ]

    def get_current_assignment(self, obj):
        assignment = obj.get_current_assignment()
        if assignment is None:
            return None
        return ChoreAssignmentSerializer(assignment, context=self.context).data

    def get_next_assignee(self, obj):
        member_map = self.context.get('member_map', {})
        assignment = obj.get_current_assignment()
        next_user = get_next_assignee_preview(obj, assignment)
        return _serialize_user(next_user, member_map)

    def get_pending_swap(self, obj):
        assignment = obj.get_current_assignment()
        if assignment is None:
            return None
        swap = (
            assignment.swap_requests.filter(status=ChoreSwapRequest.Status.PENDING)
            .select_related('requested_by', 'target_user', 'assignment__chore')
            .first()
        )
        if swap is None:
            return None
        return ChoreSwapRequestSerializer(swap, context=self.context).data


class FlexibleDateTimeField(serializers.DateTimeField):
    """Sprejme tako polni ISO datetime kot preprost datum YYYY-MM-DD (privzeto ob 18:00)."""

    def to_internal_value(self, value):
        if isinstance(value, str) and len(value.strip()) == 10:
            try:
                parsed_date = datetime.strptime(value.strip(), '%Y-%m-%d').date()
                naive = datetime.combine(parsed_date, time(18, 0))
                return timezone.make_aware(naive, timezone.get_current_timezone())
            except ValueError:
                pass
        return super().to_internal_value(value)


class ChoreCreateSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=120,
        error_messages={
            'blank': 'Naziv opravila je obvezen.',
            'required': 'Naziv opravila je obvezen.',
        },
    )
    description = serializers.CharField(
        required=False, allow_blank=True, default='', max_length=1000
    )
    recurrence = serializers.ChoiceField(
        choices=Chore.Recurrence.choices,
        default=Chore.Recurrence.WEEKLY,
    )
    start_due_at = FlexibleDateTimeField()
    participant_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=False,
    )
    first_assignee_id = serializers.IntegerField(
        required=False, allow_null=True, min_value=1
    )
    auto_include_new_members = serializers.BooleanField(required=False, default=True)

    def validate_title(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Naziv opravila ne sme biti prazen.')
        return cleaned


class ChoreUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(
        required=False, allow_blank=True, max_length=1000
    )
    recurrence = serializers.ChoiceField(
        choices=Chore.Recurrence.choices, required=False
    )
    start_due_at = FlexibleDateTimeField(required=False)
    is_active = serializers.BooleanField(required=False)
    auto_include_new_members = serializers.BooleanField(required=False)
    participant_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=False,
    )

    def validate_title(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Naziv opravila ne sme biti prazen.')
        return cleaned


class CompleteAssignmentSerializer(serializers.Serializer):
    note = serializers.CharField(
        required=False, allow_blank=True, default='', max_length=255
    )


class SwapRequestCreateSerializer(serializers.Serializer):
    target_user_id = serializers.IntegerField(min_value=1)
    message = serializers.CharField(
        required=False, allow_blank=True, default='', max_length=255
    )


class SwapRespondSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=['accept', 'reject', 'cancel'])
