"""
Napolni lokalno bazo z demo gospodinjstvom 'Stanovanje 12' (usklajeno s Figmo:
Zala, Luka, Ana, Nejc) za takojšnje ročno testiranje modula opravil.

Uporaba:
    python manage.py seed_chores_demo
    python manage.py seed_chores_demo --reset
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from chores.household_bridge import ensure_group_household
from chores.models import Chore, ChoreAssignment, ChoreParticipant, ChoreSwapRequest
from chores.services import create_chore_with_initial_assignment

User = get_user_model()


class Command(BaseCommand):
    help = 'Ustvari demo gospodinjstvo in opravila po Figma dizajnu (Stanovanje 12).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Pobriše obstoječa opravila v Stanovanju 12 in jih ustvari na novo.',
        )

    def handle(self, *args, **options):
        household = ensure_group_household('Stanovanje 12')

        demo_users = [
            ('zala', 'Zala', 'Kovač', 'zala@cimerko.si'),
            ('luka', 'Luka', 'Novak', 'luka@cimerko.si'),
            ('ana', 'Ana', 'Horvat', 'ana@cimerko.si'),
            ('nejc', 'Nejc', 'Vidmar', 'nejc@cimerko.si'),
        ]
        users = {}
        for username, first, last, email in demo_users:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': first,
                    'last_name': last,
                    'email': email,
                },
            )
            if created:
                user.set_password('cimerko123')
                user.save()
            user.groups.add(household)
            users[username] = user

        # Drugo ločeno gospodinjstvo za preverjanje izolacije podatkov (UZ-21).
        other_household = ensure_group_household('Stanovanje 99')
        maja, created = User.objects.get_or_create(
            username='maja',
            defaults={'first_name': 'Maja', 'last_name': 'Kralj', 'email': 'maja@cimerko.si'},
        )
        if created:
            maja.set_password('cimerko123')
            maja.save()
        maja.groups.add(other_household)

        if options['reset']:
            Chore.objects.filter(household_id=household.id).delete()

        if Chore.objects.filter(household_id=household.id).exists():
            self.stdout.write(
                self.style.WARNING(
                    'Demo opravila za Stanovanje 12 že obstajajo. Za ponastavitev uporabi --reset.'
                )
            )
            return

        now = timezone.now()
        order = [users['zala'].id, users['luka'].id, users['ana'].id, users['nejc'].id]

        # 1) Čiščenje kuhinje – Zala, rok čez 4 ure (sproži Opomnik < 24 h!)
        c_kitchen = create_chore_with_initial_assignment(
            household_id=household.id,
            created_by=users['zala'],
            title='Čiščenje kuhinje',
            description='Pomivanje pulta, štedilnika in pomivalnega korita.',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=now + timedelta(hours=4),
            participant_ids=order,
            first_assignee_id=users['zala'].id,
        )

        # 2) Odnašanje smeti – Luka, zamuja (rok včeraj)
        create_chore_with_initial_assignment(
            household_id=household.id,
            created_by=users['zala'],
            title='Odnašanje smeti',
            description='Ločeni odpadki: embalaža, bio in mešani odpadki.',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=now - timedelta(days=1),
            participant_ids=order,
            first_assignee_id=users['luka'].id,
        )

        # 3) Čiščenje kopalnice – Ana, rok čez 3 dni
        create_chore_with_initial_assignment(
            household_id=household.id,
            created_by=users['ana'],
            title='Čiščenje kopalnice',
            description='Umivalnik, tuš kabina, ogledalo in tla.',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=now + timedelta(days=3),
            participant_ids=order,
            first_assignee_id=users['ana'].id,
        )

        # 4) Sesanje stanovanja – aktivno čez 5 dni (Zala), z zgodovino preteklih izvedb
        c_vacuum = create_chore_with_initial_assignment(
            household_id=household.id,
            created_by=users['nejc'],
            title='Sesanje stanovanja',
            description='Hodnik, dnevna soba in skupni prostori.',
            recurrence=Chore.Recurrence.BIWEEKLY,
            start_due_at=now + timedelta(days=5),
            participant_ids=order,
            first_assignee_id=users['zala'].id,
        )

        # Dodaj preteklo zgodovino opravljenih izmen (UZ-12) za prikaz zgodovine in statistike
        past_records = [
            (c_vacuum, users['nejc'], 3, now - timedelta(days=2)),
            (c_kitchen, users['nejc'], 3, now - timedelta(days=7)),
            (c_kitchen, users['ana'], 2, now - timedelta(days=14)),
            (c_vacuum, users['luka'], 1, now - timedelta(days=16)),
        ]
        for chore_obj, member, rot_idx, done_time in past_records:
            ChoreAssignment.objects.create(
                chore=chore_obj,
                assigned_to=member,
                rotation_index=rot_idx,
                due_at=done_time,
                status=ChoreAssignment.Status.COMPLETED,
                completed_at=done_time,
                completed_by=member,
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Demo podatki za Stanovanje 12 uspešno ustvarjeni (uporabniki: zala, luka, ana, nejc / geslo: cimerko123).'
            )
        )
