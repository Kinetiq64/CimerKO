from datetime import datetime, timedelta, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .household_bridge import ensure_group_household
from .models import Chore, ChoreAssignment, ChoreSwapRequest
from .services import (
    add_one_month,
    calculate_next_due_date,
    complete_assignment,
    create_chore_with_initial_assignment,
    deactivate_chore,
    get_next_rotation_slot,
    request_swap,
    respond_swap,
    sync_member_added,
    sync_member_removed,
    update_chore_and_participants,
)

User = get_user_model()


class RotationUnitTests(TestCase):
    """Enotski testi čiste logike kroženja in datumskih intervalov (UZ-11, NFZ-12)."""

    def test_circular_rotation_wraps_around(self):
        ids = [10, 20, 30]
        self.assertEqual(get_next_rotation_slot(ids, 0), (20, 1))
        self.assertEqual(get_next_rotation_slot(ids, 1), (30, 2))
        self.assertEqual(get_next_rotation_slot(ids, 2), (10, 0))

    def test_single_participant_rotation_stays_same(self):
        self.assertEqual(get_next_rotation_slot([42], 0), (42, 0))

    def test_empty_participants_safe(self):
        self.assertEqual(get_next_rotation_slot([], 0), (None, 0))

    def test_recurrence_intervals_including_month_end(self):
        base = datetime(2026, 1, 31, 18, 0, tzinfo=dt_timezone.utc)
        self.assertEqual(
            calculate_next_due_date(base, Chore.Recurrence.DAILY),
            datetime(2026, 2, 1, 18, 0, tzinfo=dt_timezone.utc),
        )
        self.assertEqual(
            calculate_next_due_date(base, Chore.Recurrence.WEEKLY),
            datetime(2026, 2, 7, 18, 0, tzinfo=dt_timezone.utc),
        )
        self.assertEqual(
            calculate_next_due_date(base, Chore.Recurrence.BIWEEKLY),
            datetime(2026, 2, 14, 18, 0, tzinfo=dt_timezone.utc),
        )
        # 31. januar -> 28. februar (ne-prestopno leto 2026)
        self.assertEqual(
            add_one_month(base),
            datetime(2026, 2, 28, 18, 0, tzinfo=dt_timezone.utc),
        )
        # December -> januar naslednjega leta
        dec = datetime(2026, 12, 15, 18, 0, tzinfo=dt_timezone.utc)
        self.assertEqual(
            add_one_month(dec),
            datetime(2027, 1, 15, 18, 0, tzinfo=dt_timezone.utc),
        )


class ChoreServiceTests(TestCase):
    """Testi storitvene plasti: kroženje, prihod/odhod člana, deaktivacija, zamenjave."""

    def setUp(self):
        self.hh1 = ensure_group_household('Stanovanje 12')
        self.hh2 = ensure_group_household('Stanovanje 99')

        self.zala = User.objects.create_user('zala', 'zala@test.si', 'pass1234', first_name='Zala')
        self.luka = User.objects.create_user('luka', 'luka@test.si', 'pass1234', first_name='Luka')
        self.ana = User.objects.create_user('ana', 'ana@test.si', 'pass1234', first_name='Ana')
        self.nejc = User.objects.create_user('nejc', 'nejc@test.si', 'pass1234', first_name='Nejc')
        for u in (self.zala, self.luka, self.ana, self.nejc):
            u.groups.add(self.hh1)

        self.maja = User.objects.create_user('maja', 'maja@test.si', 'pass1234', first_name='Maja')
        self.maja.groups.add(self.hh2)

    def test_full_rotation_cycle_and_completion(self):
        due = timezone.now() + timedelta(days=2)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Čiščenje kuhinje',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=due,
            participant_ids=[self.zala.id, self.luka.id, self.ana.id],
            first_assignee_id=self.luka.id,
        )

        # Začne Luka (index 0 -> Luka, 1 -> Ana, 2 -> Zala)
        a1 = chore.get_current_assignment()
        self.assertEqual(a1.assigned_to, self.luka)
        self.assertEqual(a1.rotation_index, 0)

        done1, a2 = complete_assignment(a1, self.luka)
        self.assertEqual(done1.status, ChoreAssignment.Status.COMPLETED)
        self.assertEqual(done1.completed_by, self.luka)
        self.assertEqual(a2.assigned_to, self.ana)
        self.assertEqual(a2.rotation_index, 1)

        _, a3 = complete_assignment(a2, self.ana)
        self.assertEqual(a3.assigned_to, self.zala)
        self.assertEqual(a3.rotation_index, 2)

        _, a4 = complete_assignment(a3, self.zala)
        self.assertEqual(a4.assigned_to, self.luka)
        self.assertEqual(a4.rotation_index, 0)

    def test_swap_does_not_break_future_rotation_order(self):
        """UZ-13: Zamenjava termina zamenja izvajalca brez porušitve nadaljnjega krožnega reda."""
        due = timezone.now() + timedelta(days=1)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Sesanje',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=due,
            participant_ids=[self.zala.id, self.luka.id, self.ana.id],
            first_assignee_id=self.zala.id,
        )
        # Trenutno je na vrsti Zala (rotation_index=0), naslednji v redu je Luka (1).
        a1 = chore.get_current_assignment()
        swap = request_swap(a1, requested_by=self.zala, target_user=self.ana, message='Greva na izlet')
        respond_swap(swap, acting_user=self.ana, action='accept')

        a1.refresh_from_db()
        self.assertEqual(a1.assigned_to, self.ana)
        self.assertEqual(a1.rotation_index, 0)  # Krožni indeks ostane 0!

        # Ana opravi zamenjano izmeno -> naslednji mora biti še vedno Luka (index 1)!
        _, a2 = complete_assignment(a1, self.ana)
        self.assertEqual(a2.assigned_to, self.luka)
        self.assertEqual(a2.rotation_index, 1)

    def test_member_added_and_removed_adjusts_rotation_without_losing_history(self):
        """UZ-11: Prihod in odhod člana konsistentno posodobita kroženje, zgodovina ostane."""
        due = timezone.now() + timedelta(days=1)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Smeti',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=due,
            participant_ids=[self.zala.id, self.luka.id],
            first_assignee_id=self.zala.id,
        )
        # Zala opravi prvo izmeno -> na vrsti je Luka
        _, a2 = complete_assignment(chore.get_current_assignment(), self.zala)
        self.assertEqual(a2.assigned_to, self.luka)

        # Prihod Ane -> samodejno dodana na konec vrstnega reda
        added = sync_member_added(self.hh1.id, self.ana)
        self.assertEqual(added, 1)
        self.assertEqual(
            [p.user_id for p in chore.get_active_participants()],
            [self.zala.id, self.luka.id, self.ana.id],
        )

        # Odhod Luke (ki je trenutno na vrsti!) -> odprta izmena se prerazporedi brez zastoja
        reassigned = sync_member_removed(self.hh1.id, self.luka)
        self.assertEqual(reassigned, 1)
        a2.refresh_from_db()
        self.assertIn(a2.assigned_to_id, [self.zala.id, self.ana.id])
        self.assertNotEqual(a2.assigned_to_id, self.luka.id)

        # Zgodovina Zaline opravljene izmene ostane nedotaknjena
        self.assertEqual(
            chore.assignments.filter(status=ChoreAssignment.Status.COMPLETED).count(),
            1,
        )

    def test_deactivate_preserves_completed_history(self):
        """UZ-10: Deaktivacija/brisanje opravila ne izbriše zgodovine opravljenih izmen."""
        due = timezone.now() + timedelta(days=1)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Kopalnica',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=due,
            participant_ids=[self.zala.id, self.luka.id],
        )
        complete_assignment(chore.get_current_assignment(), self.zala)
        deactivate_chore(chore)

        chore.refresh_from_db()
        self.assertFalse(chore.is_active)
        self.assertIsNone(chore.get_current_assignment())
        self.assertEqual(
            ChoreAssignment.objects.filter(
                chore=chore, status=ChoreAssignment.Status.COMPLETED
            ).count(),
            1,
        )

    def test_swap_rejects_user_from_other_household(self):
        due = timezone.now() + timedelta(days=1)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Kuhinja',
            recurrence=Chore.Recurrence.DAILY,
            start_due_at=due,
            participant_ids=[self.zala.id, self.luka.id],
        )
        with self.assertRaises(ValidationError):
            request_swap(
                chore.get_current_assignment(),
                requested_by=self.zala,
                target_user=self.maja,
            )


class ChoreAPITests(TestCase):
    """Integracijski testi REST API končnih točk in izolacije gospodinjstev (UZ-10 do UZ-13, UZ-21)."""

    def setUp(self):
        self.hh1 = ensure_group_household('Stanovanje 12')
        self.hh2 = ensure_group_household('Stanovanje 99')

        self.zala = User.objects.create_user('zala', 'zala@test.si', 'pass1234', first_name='Zala')
        self.luka = User.objects.create_user('luka', 'luka@test.si', 'pass1234', first_name='Luka')
        self.ana = User.objects.create_user('ana', 'ana@test.si', 'pass1234', first_name='Ana')
        for u in (self.zala, self.luka, self.ana):
            u.groups.add(self.hh1)

        self.maja = User.objects.create_user('maja', 'maja@test.si', 'pass1234', first_name='Maja')
        self.maja.groups.add(self.hh2)

        self.client = APIClient()

    def test_unauthenticated_access_rejected(self):
        res = self.client.get('/api/chores/')
        self.assertEqual(res.status_code, 403)

    def test_create_list_edit_complete_and_history_flow(self):
        self.client.force_authenticate(user=self.zala)

        # 1. Ustvari opravilo (UZ-10)
        due_soon = (timezone.now() + timedelta(hours=5)).isoformat()
        res = self.client.post(
            '/api/chores/',
            {
                'title': 'Čiščenje kuhinje',
                'description': 'Štedilnik in pult',
                'recurrence': 'weekly',
                'start_due_at': due_soon,
                'participant_ids': [self.zala.id, self.luka.id, self.ana.id],
                'first_assignee_id': self.zala.id,
            },
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        chore_id = res.data['id']
        assignment_id = res.data['current_assignment']['id']
        self.assertEqual(res.data['current_assignment']['assigned_to']['id'], self.zala.id)
        self.assertEqual(res.data['next_assignee']['id'], self.luka.id)
        self.assertTrue(res.data['current_assignment']['is_due_soon'])

        # 2. Opomniki v 24 h (UZ-13)
        rem = self.client.get('/api/chores/reminders/?mine=1')
        self.assertEqual(rem.status_code, 200)
        self.assertEqual(len(rem.data), 1)
        self.assertEqual(rem.data[0]['chore_id'], chore_id)

        # 3. Urejanje pogostosti (UZ-10)
        patch_res = self.client.patch(
            f'/api/chores/{chore_id}/',
            {'recurrence': 'biweekly'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data['recurrence'], 'biweekly')

        # 4. Potrditev z enim klikom (UZ-12) -> avtomatsko kroženje na Luko (UZ-11)
        comp_res = self.client.post(
            f'/api/chores/assignments/{assignment_id}/complete/',
            {'note': 'Vse pospravljeno'},
            format='json',
        )
        self.assertEqual(comp_res.status_code, 200)
        self.assertEqual(comp_res.data['completed']['status'], 'completed')
        self.assertEqual(comp_res.data['next_assignment']['assigned_to']['id'], self.luka.id)

        # 5. Zgodovina in statistika pravičnosti (UZ-12)
        hist = self.client.get('/api/chores/history/')
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(hist.data['total_completed'], 1)
        self.assertEqual(len(hist.data['history']), 1)
        zala_stat = next(s for s in hist.data['stats'] if s['member']['id'] == self.zala.id)
        self.assertEqual(zala_stat['completed_count'], 1)
        self.assertEqual(zala_stat['share_percent'], 100)

        # 6. Mehko brisanje (deaktivacija) ohrani zgodovino (UZ-10)
        del_res = self.client.delete(f'/api/chores/{chore_id}/')
        self.assertEqual(del_res.status_code, 204)
        list_res = self.client.get('/api/chores/')
        self.assertEqual(len(list_res.data), 0)
        hist_after = self.client.get('/api/chores/history/')
        self.assertEqual(hist_after.data['total_completed'], 1)

    def test_swap_api_flow(self):
        self.client.force_authenticate(user=self.zala)
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Odnašanje smeti',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=timezone.now() + timedelta(days=1),
            participant_ids=[self.zala.id, self.luka.id, self.ana.id],
            first_assignee_id=self.zala.id,
        )
        assignment_id = chore.get_current_assignment().id

        # Zala prosi Ano za zamenjavo
        res = self.client.post(
            f'/api/chores/assignments/{assignment_id}/swap/',
            {'target_user_id': self.ana.id, 'message': 'Sem na vajah'},
            format='json',
        )
        self.assertEqual(res.status_code, 201)
        swap_id = res.data['id']

        # Luka NE sme potrditi Anine prošnje
        self.client.force_authenticate(user=self.luka)
        bad = self.client.post(
            f'/api/chores/swaps/{swap_id}/respond/',
            {'action': 'accept'},
            format='json',
        )
        self.assertEqual(bad.status_code, 400)

        # Ana potrdi prošnjo
        self.client.force_authenticate(user=self.ana)
        ok = self.client.post(
            f'/api/chores/swaps/{swap_id}/respond/',
            {'action': 'accept'},
            format='json',
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['status'], ChoreSwapRequest.Status.ACCEPTED)

        detail = self.client.get(f'/api/chores/{chore.id}/')
        self.assertEqual(detail.data['current_assignment']['assigned_to']['id'], self.ana.id)
        # Naslednji v krogu ostane Luka!
        self.assertEqual(detail.data['next_assignee']['id'], self.luka.id)

    def test_household_isolation_blocks_other_household_user(self):
        """UZ-21 / NFZ-05: Član tujega gospodinjstva dobi 404 in ne vidi opravil."""
        chore = create_chore_with_initial_assignment(
            household_id=self.hh1.id,
            created_by=self.zala,
            title='Skrivno opravilo Stanovanja 12',
            recurrence=Chore.Recurrence.WEEKLY,
            start_due_at=timezone.now() + timedelta(days=2),
            participant_ids=[self.zala.id, self.luka.id],
        )
        assignment_id = chore.get_current_assignment().id

        # Maja je iz Stanovanja 99
        self.client.force_authenticate(user=self.maja)

        self.assertEqual(self.client.get('/api/chores/').data, [])
        self.assertEqual(self.client.get(f'/api/chores/{chore.id}/').status_code, 404)
        self.assertEqual(
            self.client.patch(f'/api/chores/{chore.id}/', {'title': 'Hacked'}, format='json').status_code,
            404,
        )
        self.assertEqual(self.client.delete(f'/api/chores/{chore.id}/').status_code, 404)
        self.assertEqual(
            self.client.post(f'/api/chores/assignments/{assignment_id}/complete/').status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                f'/api/chores/assignments/{assignment_id}/swap/',
                {'target_user_id': self.maja.id},
                format='json',
            ).status_code,
            404,
        )

    def test_dev_endpoints_disabled_in_production(self):
        with self.settings(DEBUG=False):
            res = self.client.post('/api/chores/dev/switch-user/', {'username': 'zala'}, format='json')
            self.assertEqual(res.status_code, 404)
            preview_res = self.client.get('/preview/opravila/')
            self.assertEqual(preview_res.status_code, 404)

    def test_dev_preview_loads_and_sets_csrf_in_debug(self):
        with self.settings(DEBUG=True):
            res = self.client.get('/preview/opravila/')
            self.assertEqual(res.status_code, 200)
            self.assertIn('Gospodinjska opravila', res.content.decode('utf-8'))
            self.assertIn('csrftoken', res.cookies)
