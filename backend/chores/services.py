"""
Poslovna logika za krožno dodeljevanje opravil, zaključevanje izmen,
prilagoditev ob prihodu/odhodu člana in zamenjave terminov (UZ-10 do UZ-13).
"""

import calendar
from datetime import datetime, timedelta
from typing import Optional

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .household_bridge import get_household_members, user_in_household
from .models import Chore, ChoreAssignment, ChoreParticipant, ChoreSwapRequest

User = get_user_model()


def add_one_month(dt: datetime) -> datetime:
    """Doda natanko 1 koledarski mesec z varnim omejevanjem zadnjega dne v mesecu."""
    year = dt.year + (1 if dt.month == 12 else 0)
    month = 1 if dt.month == 12 else dt.month + 1
    last_day = calendar.monthrange(year, month)[1]
    day = min(dt.day, last_day)
    return dt.replace(year=year, month=month, day=day)


def calculate_next_due_date(current_due: datetime, recurrence: str) -> datetime:
    """Izračuna naslednji rok izvedbe glede na izbrani interval ponavljanja."""
    if recurrence == Chore.Recurrence.DAILY:
        return current_due + timedelta(days=1)
    if recurrence == Chore.Recurrence.WEEKLY:
        return current_due + timedelta(days=7)
    if recurrence == Chore.Recurrence.BIWEEKLY:
        return current_due + timedelta(days=14)
    if recurrence == Chore.Recurrence.MONTHLY:
        return add_one_month(current_due)
    raise ValidationError(f'Nepodprt interval ponavljanja: {recurrence}')


def get_next_rotation_slot(
    ordered_user_ids: list[int],
    current_rotation_index: int,
) -> tuple[Optional[int], int]:
    """
    Čista funkcija za izračun naslednjega udeleženca in indeksa v krožnem redu.

    Uporablja `current_rotation_index` namesto dejanskega izvajalca trenutne
    izmene, zato enokratna zamenjava termina (UZ-13) ne poruši pravičnega reda.
    """
    if not ordered_user_ids:
        return None, 0
    next_index = (current_rotation_index + 1) % len(ordered_user_ids)
    return ordered_user_ids[next_index], next_index


def get_next_assignee_preview(chore: Chore, current_assignment: Optional[ChoreAssignment]):
    """Vrne uporabnika, ki je na vrsti v naslednjem ciklu (za prikaz 'Naslednjič: ...')."""
    participants = chore.get_active_participants()
    if not participants or current_assignment is None:
        return None
    ordered_ids = [p.user_id for p in participants]
    next_user_id, _ = get_next_rotation_slot(ordered_ids, current_assignment.rotation_index)
    for p in participants:
        if p.user_id == next_user_id:
            return p.user
    return None


@transaction.atomic
def create_chore_with_initial_assignment(
    *,
    household_id: int,
    created_by,
    title: str,
    recurrence: str,
    start_due_at: datetime,
    description: str = '',
    participant_ids: Optional[list[int]] = None,
    first_assignee_id: Optional[int] = None,
    auto_include_new_members: bool = True,
) -> Chore:
    """Ustvari ponavljajoče opravilo, zapiše krožni vrstni red in ustvari prvo izmeno."""
    household_members = list(get_household_members(household_id))
    valid_member_ids = [u.id for u in household_members]
    if not valid_member_ids:
        raise ValidationError('Gospodinjstvo nima aktivnih članov.')

    if participant_ids:
        # Ohrani vrstni red brez podvojitev in preveri pripadnost gospodinjstvu.
        seen = set()
        ordered_ids = []
        for uid in participant_ids:
            if uid not in valid_member_ids:
                raise ValidationError('Vsi udeleženci morajo biti člani istega gospodinjstva.')
            if uid not in seen:
                seen.add(uid)
                ordered_ids.append(uid)
    else:
        ordered_ids = list(valid_member_ids)

    if not ordered_ids:
        raise ValidationError('Izbrati je treba vsaj enega udeleženca.')

    if first_assignee_id is not None:
        if first_assignee_id not in ordered_ids:
            if first_assignee_id in valid_member_ids:
                ordered_ids.insert(0, first_assignee_id)
            else:
                raise ValidationError('Prvi zadolženi mora biti član istega gospodinjstva.')
        else:
            # Zavrti seznam tako, da izbrani prvi zadolženi začne na indeksu 0.
            idx = ordered_ids.index(first_assignee_id)
            ordered_ids = ordered_ids[idx:] + ordered_ids[:idx]

    chore = Chore.objects.create(
        household_id=household_id,
        title=title.strip(),
        description=description.strip(),
        recurrence=recurrence,
        start_due_at=start_due_at,
        auto_include_new_members=auto_include_new_members,
        created_by=created_by,
    )

    ChoreParticipant.objects.bulk_create([
        ChoreParticipant(chore=chore, user_id=uid, position=pos, is_active=True)
        for pos, uid in enumerate(ordered_ids)
    ])

    ChoreAssignment.objects.create(
        chore=chore,
        assigned_to_id=ordered_ids[0],
        rotation_index=0,
        due_at=start_due_at,
        status=ChoreAssignment.Status.PENDING,
    )
    return chore


@transaction.atomic
def update_chore_and_participants(
    chore: Chore,
    *,
    title: Optional[str] = None,
    description: Optional[str] = None,
    recurrence: Optional[str] = None,
    start_due_at: Optional[datetime] = None,
    is_active: Optional[bool] = None,
    auto_include_new_members: Optional[bool] = None,
    participant_ids: Optional[list[int]] = None,
) -> Chore:
    """Posodobi opravilo in po potrebi udeležence brez izgube pretekle zgodovine (UZ-10)."""
    if title is not None:
        chore.title = title.strip()
    if description is not None:
        chore.description = description.strip()
    if recurrence is not None:
        chore.recurrence = recurrence
    if start_due_at is not None:
        chore.start_due_at = start_due_at
    if is_active is not None:
        chore.is_active = is_active
    if auto_include_new_members is not None:
        chore.auto_include_new_members = auto_include_new_members
    chore.save()

    if participant_ids is not None:
        valid_member_ids = set(
            get_household_members(chore.household_id).values_list('id', flat=True)
        )
        seen = set()
        ordered_ids = []
        for uid in participant_ids:
            if uid not in valid_member_ids:
                raise ValidationError('Vsi udeleženci morajo biti člani istega gospodinjstva.')
            if uid not in seen:
                seen.add(uid)
                ordered_ids.append(uid)
        if not ordered_ids:
            raise ValidationError('Opravilo mora imeti vsaj enega aktivnega udeleženca.')

        # Deaktiviraj stare, ki niso več na seznamu; posodobi ali dodaj aktivne.
        chore.participants.exclude(user_id__in=ordered_ids).update(is_active=False)
        for pos, uid in enumerate(ordered_ids):
            ChoreParticipant.objects.update_or_create(
                chore=chore,
                user_id=uid,
                defaults={'position': pos, 'is_active': True},
            )

        # Uskladi trenutno odprto izmeno, če dodeljeni član ni več udeleženec.
        current = chore.get_current_assignment()
        if current is not None:
            if current.assigned_to_id not in ordered_ids:
                new_index = current.rotation_index % len(ordered_ids)
                current.assigned_to_id = ordered_ids[new_index]
                current.rotation_index = new_index
                current.save(update_fields=['assigned_to', 'rotation_index'])
            else:
                current.rotation_index = ordered_ids.index(current.assigned_to_id)
                current.save(update_fields=['rotation_index'])

    if is_active is False:
        # Prekliči odprte izmene in prošnje, zgodovina `completed` pa ostane!
        pending_ids = list(
            chore.assignments.filter(status=ChoreAssignment.Status.PENDING).values_list(
                'id', flat=True
            )
        )
        if pending_ids:
            ChoreSwapRequest.objects.filter(
                assignment_id__in=pending_ids,
                status=ChoreSwapRequest.Status.PENDING,
            ).update(
                status=ChoreSwapRequest.Status.CANCELLED,
                resolved_at=timezone.now(),
            )
            chore.assignments.filter(id__in=pending_ids).update(
                status=ChoreAssignment.Status.SKIPPED
            )
    elif is_active is True and chore.get_current_assignment() is None:
        # Ob ponovni aktivaciji ustvari svežo odprto izmeno.
        participants = chore.get_active_participants()
        if participants:
            ChoreAssignment.objects.create(
                chore=chore,
                assigned_to=participants[0].user,
                rotation_index=0,
                due_at=max(chore.start_due_at, timezone.now() + timedelta(days=1)),
                status=ChoreAssignment.Status.PENDING,
            )

    return chore


@transaction.atomic
def deactivate_chore(chore: Chore) -> Chore:
    """Mehko deaktivira opravilo brez izgube zgodovine opravljenih izmen (UZ-10)."""
    return update_chore_and_participants(chore, is_active=False)


@transaction.atomic
def complete_assignment(
    assignment: ChoreAssignment,
    acting_user,
    note: str = '',
    now: Optional[datetime] = None,
) -> tuple[ChoreAssignment, Optional[ChoreAssignment]]:
    """
    Označi izmeno kot opravljeno z enim klikom (UZ-12) in samodejno ustvari
    naslednjo izmeno za naslednjega člana v krožnem redu (UZ-11).
    """
    if assignment.status != ChoreAssignment.Status.PENDING:
        raise ValidationError('To opravilo je že zaključeno.')

    timestamp = now or timezone.now()
    assignment.status = ChoreAssignment.Status.COMPLETED
    assignment.completed_at = timestamp
    assignment.completed_by = acting_user
    if note:
        assignment.note = note.strip()[:255]
    assignment.save(
        update_fields=['status', 'completed_at', 'completed_by', 'note']
    )

    # Prekliči morebitne odprte prošnje za zamenjavo te izmene.
    assignment.swap_requests.filter(status=ChoreSwapRequest.Status.PENDING).update(
        status=ChoreSwapRequest.Status.CANCELLED,
        resolved_at=timestamp,
    )

    chore = assignment.chore
    if not chore.is_active:
        return assignment, None

    participants = chore.get_active_participants()
    if not participants:
        return assignment, None

    ordered_ids = [p.user_id for p in participants]
    next_user_id, next_index = get_next_rotation_slot(
        ordered_ids,
        assignment.rotation_index,
    )

    # Izračunaj naslednji rok; če je bilo opravilo močno zamujeno, pomakni v prihodnost.
    next_due = calculate_next_due_date(assignment.due_at, chore.recurrence)
    while next_due <= timestamp:
        next_due = calculate_next_due_date(next_due, chore.recurrence)

    next_assignment = ChoreAssignment.objects.create(
        chore=chore,
        assigned_to_id=next_user_id,
        rotation_index=next_index,
        due_at=next_due,
        status=ChoreAssignment.Status.PENDING,
    )
    return assignment, next_assignment


@transaction.atomic
def request_swap(
    assignment: ChoreAssignment,
    requested_by,
    target_user,
    message: str = '',
) -> ChoreSwapRequest:
    """Pošlje prošnjo za zamenjavo termina drugemu članu gospodinjstva (UZ-13)."""
    if assignment.status != ChoreAssignment.Status.PENDING:
        raise ValidationError('Zamenjati je mogoče samo aktivno (neopravljeno) izmeno.')
    if assignment.assigned_to_id != requested_by.id:
        raise ValidationError('Prošnjo za zamenjavo lahko pošlje le trenutno zadolženi član.')
    if target_user.id == requested_by.id:
        raise ValidationError('Termina ne moreš zamenjati sam s seboj.')
    if not user_in_household(target_user, assignment.chore.household_id):
        raise ValidationError('Izbrani uporabnik ni član tega gospodinjstva.')

    # Prekliči prejšnje odprte prošnje za isto izmeno, da je aktivna največ ena.
    assignment.swap_requests.filter(status=ChoreSwapRequest.Status.PENDING).update(
        status=ChoreSwapRequest.Status.CANCELLED,
        resolved_at=timezone.now(),
    )

    return ChoreSwapRequest.objects.create(
        assignment=assignment,
        requested_by=requested_by,
        target_user=target_user,
        message=message.strip()[:255],
        status=ChoreSwapRequest.Status.PENDING,
    )


@transaction.atomic
def respond_swap(
    swap_request: ChoreSwapRequest,
    acting_user,
    action: str,
) -> ChoreSwapRequest:
    """
    Potrdi, zavrne ali prekliče prošnjo za zamenjavo termina (UZ-13).
    Ob potrditvi se zamenja `assigned_to`, `rotation_index` pa ostane enak,
    tako da naslednji cikel ohrani prvotni krožni vrstni red.
    """
    if swap_request.status != ChoreSwapRequest.Status.PENDING:
        raise ValidationError('Ta prošnja za zamenjavo je bila že razrešena.')

    now = timezone.now()

    if action == 'cancel':
        if acting_user.id != swap_request.requested_by_id:
            raise ValidationError('Prošnjo lahko prekliče le njen pošiljatelj.')
        swap_request.status = ChoreSwapRequest.Status.CANCELLED
        swap_request.resolved_at = now
        swap_request.save(update_fields=['status', 'resolved_at'])
        return swap_request

    if acting_user.id != swap_request.target_user_id:
        raise ValidationError('Na prošnjo lahko odgovori le ciljni sostanovalec.')

    if action == 'reject':
        swap_request.status = ChoreSwapRequest.Status.REJECTED
        swap_request.resolved_at = now
        swap_request.save(update_fields=['status', 'resolved_at'])
        return swap_request

    if action == 'accept':
        assignment = swap_request.assignment
        if assignment.status != ChoreAssignment.Status.PENDING:
            raise ValidationError('Opravilo je bilo medtem že zaključeno.')

        # Ključno (UZ-13): spremenimo samo assigned_to, rotation_index ostane nespremenjen!
        assignment.assigned_to = swap_request.target_user
        assignment.save(update_fields=['assigned_to'])

        swap_request.status = ChoreSwapRequest.Status.ACCEPTED
        swap_request.resolved_at = now
        swap_request.save(update_fields=['status', 'resolved_at'])
        return swap_request

    raise ValidationError('Neveljavna akcija (dovoljeno: accept, reject, cancel).')


@transaction.atomic
def sync_member_added(household_id: int, user) -> int:
    """
    Ob prihodu novega člana ga samodejno doda na konec krožnega vrstnega reda
    vseh aktivnih opravil z vklopljeno možnostjo `auto_include_new_members` (UZ-11).
    """
    updated = 0
    chores = Chore.objects.filter(
        household_id=household_id,
        is_active=True,
        auto_include_new_members=True,
    )
    for chore in chores:
        existing = chore.participants.filter(user=user).first()
        active_count = chore.participants.filter(is_active=True).count()
        if existing:
            if not existing.is_active:
                existing.is_active = True
                existing.position = active_count
                existing.save(update_fields=['is_active', 'position'])
                updated += 1
        else:
            ChoreParticipant.objects.create(
                chore=chore,
                user=user,
                position=active_count,
                is_active=True,
            )
            updated += 1
    return updated


@transaction.atomic
def sync_member_removed(household_id: int, user) -> int:
    """
    Ob odhodu člana ga izključi iz nadaljnjega kroženja in njegove odprte izmene
    samodejno prerazporedi naslednjemu aktivnemu članu brez zastoja (UZ-11).
    Pretekla zgodovina (`completed`) ostane v celoti ohranjena.
    """
    reassigned = 0
    chores = Chore.objects.filter(household_id=household_id, is_active=True)

    for chore in chores:
        participant = chore.participants.filter(user=user, is_active=True).first()
        if participant:
            participant.is_active = False
            participant.save(update_fields=['is_active'])

        # Normaliziraj pozicije preostalih aktivnih članov.
        remaining = list(
            chore.participants.filter(is_active=True, user__is_active=True).order_by(
                'position', 'id'
            )
        )
        for new_pos, p in enumerate(remaining):
            if p.position != new_pos:
                p.position = new_pos
                p.save(update_fields=['position'])

        # Prerazporedi morebitne odprte izmene odhajajočega člana.
        pending_for_user = chore.assignments.filter(
            status=ChoreAssignment.Status.PENDING,
            assigned_to=user,
        )
        for assignment in pending_for_user:
            # Prekliči morebitne prošnje za zamenjavo.
            assignment.swap_requests.filter(
                status=ChoreSwapRequest.Status.PENDING
            ).update(
                status=ChoreSwapRequest.Status.CANCELLED,
                resolved_at=timezone.now(),
            )
            if remaining:
                new_index = assignment.rotation_index % len(remaining)
                assignment.assigned_to = remaining[new_index].user
                assignment.rotation_index = new_index
                assignment.save(update_fields=['assigned_to', 'rotation_index'])
                reassigned += 1
            else:
                assignment.assigned_to = None
                assignment.save(update_fields=['assigned_to'])

        # Prekliči še prošnje, kjer je odhajajoči član ciljni uporabnik.
        ChoreSwapRequest.objects.filter(
            assignment__chore=chore,
            target_user=user,
            status=ChoreSwapRequest.Status.PENDING,
        ).update(
            status=ChoreSwapRequest.Status.CANCELLED,
            resolved_at=timezone.now(),
        )

    return reassigned
