from django.contrib import admin

from .models import Chore, ChoreAssignment, ChoreParticipant, ChoreSwapRequest


class ChoreParticipantInline(admin.TabularInline):
    model = ChoreParticipant
    extra = 0


@admin.register(Chore)
class ChoreAdmin(admin.ModelAdmin):
    list_display = ('title', 'household_id', 'recurrence', 'is_active', 'start_due_at')
    list_filter = ('recurrence', 'is_active', 'household_id')
    search_fields = ('title', 'description')
    inlines = [ChoreParticipantInline]


@admin.register(ChoreAssignment)
class ChoreAssignmentAdmin(admin.ModelAdmin):
    list_display = ('chore', 'assigned_to', 'due_at', 'status', 'rotation_index', 'completed_at')
    list_filter = ('status', 'chore__household_id')
    search_fields = ('chore__title', 'assigned_to__username')


@admin.register(ChoreSwapRequest)
class ChoreSwapRequestAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'requested_by', 'target_user', 'status', 'created_at')
    list_filter = ('status',)
