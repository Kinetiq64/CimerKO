from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Chore(models.Model):
    """Ponavljajoče gospodinjsko opravilo znotraj gospodinjstva (UZ-10)."""

    class Recurrence(models.TextChoices):
        DAILY = 'daily', 'Dnevno'
        WEEKLY = 'weekly', 'Tedensko'
        BIWEEKLY = 'biweekly', 'Dvotedensko'
        MONTHLY = 'monthly', 'Mesečno'

    household_id = models.PositiveBigIntegerField(
        db_index=True,
        help_text='ID gospodinjstva za izolacijo podatkov (NFZ-05).',
    )
    title = models.CharField(max_length=120, verbose_name='Naziv opravila')
    description = models.TextField(blank=True, default='', verbose_name='Kratek opis')
    recurrence = models.CharField(
        max_length=16,
        choices=Recurrence.choices,
        default=Recurrence.WEEKLY,
        verbose_name='Ponavljanje',
    )
    start_due_at = models.DateTimeField(verbose_name='Začetni rok')
    is_active = models.BooleanField(
        default=True,
        help_text='Deaktivirana opravila ostanejo v zgodovini opravljenih izmen.',
    )
    auto_include_new_members = models.BooleanField(
        default=True,
        help_text='Ali se novi člani gospodinjstva samodejno dodajo v krožni red.',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_chores',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at', 'id']
        verbose_name = 'Opravilo'
        verbose_name_plural = 'Opravila'

    def __str__(self) -> str:
        return f'{self.title} ({self.get_recurrence_display()})'

    def get_active_participants(self):
        return list(
            self.participants.filter(is_active=True, user__is_active=True)
            .select_related('user')
            .order_by('position', 'id')
        )

    def get_current_assignment(self):
        return (
            self.assignments.filter(status=ChoreAssignment.Status.PENDING)
            .select_related('assigned_to')
            .order_by('due_at', 'id')
            .first()
        )


class ChoreParticipant(models.Model):
    """Urejen krožni vrstni red udeležencev pri posameznem opravilu (UZ-11)."""

    chore = models.ForeignKey(
        Chore,
        on_delete=models.CASCADE,
        related_name='participants',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='chore_participations',
    )
    position = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['position', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['chore', 'user'],
                name='unique_chore_participant',
            ),
        ]
        verbose_name = 'Udeleženec opravila'
        verbose_name_plural = 'Udeleženci opravil'

    def __str__(self) -> str:
        return f'{self.chore.title}: #{self.position} {self.user}'


class ChoreAssignment(models.Model):
    """Konkretna izmena opravila z rokom, zadolženim članom in statusom (UZ-11, UZ-12)."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Prihaja'
        COMPLETED = 'completed', 'Opravljeno'
        SKIPPED = 'skipped', 'Preskočeno'

    chore = models.ForeignKey(
        Chore,
        on_delete=models.CASCADE,
        related_name='assignments',
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='chore_assignments',
    )
    rotation_index = models.PositiveIntegerField(
        default=0,
        help_text='Položaj v krožnem redu; zamenjava termina tega ne spremeni (UZ-13).',
    )
    due_at = models.DateTimeField(db_index=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='completed_chore_assignments',
    )
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['due_at', 'id']
        verbose_name = 'Izmena opravila'
        verbose_name_plural = 'Izmene opravil'

    def __str__(self) -> str:
        return f'{self.chore.title} -> {self.assigned_to} ({self.display_status})'

    @property
    def is_overdue(self) -> bool:
        return self.status == self.Status.PENDING and self.due_at < timezone.now()

    @property
    def is_due_soon(self) -> bool:
        """True, če rok poteče v naslednjih 24 urah (UZ-13)."""
        if self.status != self.Status.PENDING:
            return False
        now = timezone.now()
        return now <= self.due_at <= now + timedelta(hours=24)

    @property
    def display_status(self) -> str:
        if self.status == self.Status.COMPLETED:
            return 'Opravljeno'
        if self.status == self.Status.SKIPPED:
            return 'Preskočeno'
        if self.is_overdue:
            return 'Zamuja'
        return 'Prihaja'


class ChoreSwapRequest(models.Model):
    """Prošnja za zamenjavo termina opravila med dvema članoma (UZ-13)."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'V čakanju'
        ACCEPTED = 'accepted', 'Potrjeno'
        REJECTED = 'rejected', 'Zavrnjeno'
        CANCELLED = 'cancelled', 'Preklicano'

    assignment = models.ForeignKey(
        ChoreAssignment,
        on_delete=models.CASCADE,
        related_name='swap_requests',
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_chore_swap_requests',
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_chore_swap_requests',
    )
    message = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', 'id']
        verbose_name = 'Prošnja za zamenjavo'
        verbose_name_plural = 'Prošnje za zamenjavo'

    def __str__(self) -> str:
        return (
            f'Zamenjava {self.assignment.chore.title}: '
            f'{self.requested_by} -> {self.target_user} ({self.status})'
        )
