from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .household_bridge import (
    get_household_members,
    get_member_color_map,
    get_user_household,
)
from .models import Chore, ChoreAssignment, ChoreSwapRequest
from .serializers import (
    ChoreAssignmentSerializer,
    ChoreCreateSerializer,
    ChoreSerializer,
    ChoreSwapRequestSerializer,
    ChoreUpdateSerializer,
    CompleteAssignmentSerializer,
    SwapRequestCreateSerializer,
    SwapRespondSerializer,
)
from .services import (
    complete_assignment,
    create_chore_with_initial_assignment,
    deactivate_chore,
    request_swap,
    respond_swap,
    update_chore_and_participants,
)

User = get_user_model()


def _require_household(request):
    """Vrne gospodinjstvo prijavljenega uporabnika ali sproži 403 Response."""
    household = get_user_household(request.user)
    if household is None:
        return None, Response(
            {'detail': 'Uporabnik še ni vključen v nobeno gospodinjstvo.'},
            status=status.HTTP_403_FORBIDDEN,
        )
    return household, None


def _get_household_chore_or_404(chore_id: int, household_id: int) -> Chore:
    """
    Izolacija gospodinjstev (NFZ-05 / UZ-21):
    Opravilo tujega gospodinjstva vrne 404 Not Found.
    """
    return get_object_or_404(Chore, pk=chore_id, household_id=household_id)


def _get_household_assignment_or_404(
    assignment_id: int, household_id: int
) -> ChoreAssignment:
    return get_object_or_404(
        ChoreAssignment.objects.select_related('chore', 'assigned_to', 'completed_by'),
        pk=assignment_id,
        chore__household_id=household_id,
    )


class ChoreContextView(APIView):
    """Vrne kontekst trenutnega uporabnika, gospodinjstva in članov."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        household, err = _require_household(request)
        if err:
            return err
        member_map = get_member_color_map(household.id)
        return Response({
            'current_user': member_map.get(request.user.id),
            'household': {
                'id': household.id,
                'name': household.name,
            },
            'members': list(member_map.values()),
            'debug': settings.DEBUG,
        })


class ChoreListCreateView(APIView):
    """Seznam opravil gospodinjstva in dodajanje novega ponavljajočega opravila (UZ-10)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        household, err = _require_household(request)
        if err:
            return err

        include_inactive = request.query_params.get('include_inactive') in ('1', 'true')
        only_mine = request.query_params.get('mine') in ('1', 'true')

        qs = Chore.objects.filter(household_id=household.id).prefetch_related(
            'participants__user',
            'assignments__assigned_to',
            'assignments__completed_by',
            'assignments__swap_requests__requested_by',
            'assignments__swap_requests__target_user',
        )
        if not include_inactive:
            qs = qs.filter(is_active=True)

        chores = list(qs)
        if only_mine:
            chores = [
                c
                for c in chores
                if (a := c.get_current_assignment()) is not None
                and a.assigned_to_id == request.user.id
            ]

        # Razvrsti: najprej zamujena, nato kmalu zapadla / po najbližjem roku.
        def sort_key(chore):
            cur = chore.get_current_assignment()
            if cur is None:
                return (2, timezone.now() + timedelta(days=36500), chore.id)
            priority = 0 if cur.is_overdue else 1
            return (priority, cur.due_at, chore.id)

        chores.sort(key=sort_key)

        member_map = get_member_color_map(household.id)
        serializer = ChoreSerializer(
            chores,
            many=True,
            context={'request': request, 'member_map': member_map},
        )
        return Response(serializer.data)

    def post(self, request):
        household, err = _require_household(request)
        if err:
            return err

        in_ser = ChoreCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        data = in_ser.validated_data

        try:
            chore = create_chore_with_initial_assignment(
                household_id=household.id,
                created_by=request.user,
                title=data['title'],
                description=data.get('description', ''),
                recurrence=data['recurrence'],
                start_due_at=data['start_due_at'],
                participant_ids=data.get('participant_ids'),
                first_assignee_id=data.get('first_assignee_id'),
                auto_include_new_members=data.get('auto_include_new_members', True),
            )
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member_map = get_member_color_map(household.id)
        out_ser = ChoreSerializer(
            chore,
            context={'request': request, 'member_map': member_map},
        )
        return Response(out_ser.data, status=status.HTTP_201_CREATED)


class ChoreDetailView(APIView):
    """Podrobnosti, urejanje in mehka deaktivacija posameznega opravila (UZ-10)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, chore_id: int):
        household, err = _require_household(request)
        if err:
            return err
        chore = _get_household_chore_or_404(chore_id, household.id)
        member_map = get_member_color_map(household.id)
        return Response(
            ChoreSerializer(
                chore, context={'request': request, 'member_map': member_map}
            ).data
        )

    def patch(self, request, chore_id: int):
        household, err = _require_household(request)
        if err:
            return err
        chore = _get_household_chore_or_404(chore_id, household.id)

        in_ser = ChoreUpdateSerializer(data=request.data, partial=True)
        in_ser.is_valid(raise_exception=True)
        data = in_ser.validated_data

        try:
            chore = update_chore_and_participants(chore, **data)
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member_map = get_member_color_map(household.id)
        return Response(
            ChoreSerializer(
                chore, context={'request': request, 'member_map': member_map}
            ).data
        )

    def delete(self, request, chore_id: int):
        household, err = _require_household(request)
        if err:
            return err
        chore = _get_household_chore_or_404(chore_id, household.id)
        deactivate_chore(chore)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CompleteAssignmentView(APIView):
    """Potrditev opravila z enim klikom in samodejna rotacija na naslednjega člana (UZ-11, UZ-12)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, assignment_id: int):
        household, err = _require_household(request)
        if err:
            return err
        assignment = _get_household_assignment_or_404(assignment_id, household.id)

        in_ser = CompleteAssignmentSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)

        try:
            completed, next_assignment = complete_assignment(
                assignment,
                acting_user=request.user,
                note=in_ser.validated_data.get('note', ''),
            )
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member_map = get_member_color_map(household.id)
        ctx = {'request': request, 'member_map': member_map}
        return Response({
            'completed': ChoreAssignmentSerializer(completed, context=ctx).data,
            'next_assignment': (
                ChoreAssignmentSerializer(next_assignment, context=ctx).data
                if next_assignment
                else None
            ),
            'chore': ChoreSerializer(completed.chore, context=ctx).data,
        })


class ChoreHistoryView(APIView):
    """Kronološka zgodovina opravljenih opravil in statistika pravičnosti na člana (UZ-12)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        household, err = _require_household(request)
        if err:
            return err

        completed_qs = (
            ChoreAssignment.objects.filter(
                chore__household_id=household.id,
                status=ChoreAssignment.Status.COMPLETED,
            )
            .select_related('chore', 'assigned_to', 'completed_by')
            .order_by('-completed_at', '-id')
        )

        limit = min(int(request.query_params.get('limit', 50)), 200)
        history_items = list(completed_qs[:limit])

        member_map = get_member_color_map(household.id)
        counts_by_user = {
            row['completed_by']: row['total']
            for row in completed_qs.values('completed_by').annotate(total=Count('id'))
            if row['completed_by'] is not None
        }
        total_completed = sum(counts_by_user.values())

        stats = []
        for uid, member in member_map.items():
            cnt = counts_by_user.get(uid, 0)
            pct = round((cnt / total_completed) * 100) if total_completed else 0
            stats.append({
                'member': member,
                'completed_count': cnt,
                'share_percent': pct,
            })
        stats.sort(key=lambda s: (-s['completed_count'], s['member']['name']))

        return Response({
            'total_completed': total_completed,
            'stats': stats,
            'history': ChoreAssignmentSerializer(
                history_items,
                many=True,
                context={'request': request, 'member_map': member_map},
            ).data,
        })


class ChoreRemindersView(APIView):
    """Vrne opomnike za opravila z rokom v naslednjih 24 urah in zapadla opravila (UZ-13)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        household, err = _require_household(request)
        if err:
            return err

        horizon = timezone.now() + timedelta(hours=24)
        qs = (
            ChoreAssignment.objects.filter(
                chore__household_id=household.id,
                chore__is_active=True,
                status=ChoreAssignment.Status.PENDING,
                due_at__lte=horizon,
            )
            .select_related('chore', 'assigned_to')
            .order_by('due_at', 'id')
        )
        if request.query_params.get('mine') in ('1', 'true'):
            qs = qs.filter(assigned_to=request.user)

        member_map = get_member_color_map(household.id)
        return Response(
            ChoreAssignmentSerializer(
                qs,
                many=True,
                context={'request': request, 'member_map': member_map},
            ).data
        )


class ChoreSwapListView(APIView):
    """Seznam aktivnih in nedavnih prošenj za zamenjavo termina v gospodinjstvu (UZ-13)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        household, err = _require_household(request)
        if err:
            return err

        qs = (
            ChoreSwapRequest.objects.filter(
                assignment__chore__household_id=household.id
            )
            .select_related('assignment__chore', 'requested_by', 'target_user')
            .order_by('-created_at')
        )
        if request.query_params.get('status') == 'pending':
            qs = qs.filter(status=ChoreSwapRequest.Status.PENDING)

        member_map = get_member_color_map(household.id)
        return Response(
            ChoreSwapRequestSerializer(
                qs[:30],
                many=True,
                context={'request': request, 'member_map': member_map},
            ).data
        )


class CreateSwapRequestView(APIView):
    """Pošlje prošnjo za zamenjavo termina drugemu članu (UZ-13)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, assignment_id: int):
        household, err = _require_household(request)
        if err:
            return err
        assignment = _get_household_assignment_or_404(assignment_id, household.id)

        in_ser = SwapRequestCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)

        target_user = get_object_or_404(User, pk=in_ser.validated_data['target_user_id'])
        try:
            swap = request_swap(
                assignment=assignment,
                requested_by=request.user,
                target_user=target_user,
                message=in_ser.validated_data.get('message', ''),
            )
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member_map = get_member_color_map(household.id)
        return Response(
            ChoreSwapRequestSerializer(
                swap, context={'request': request, 'member_map': member_map}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class RespondSwapRequestView(APIView):
    """Potrdi, zavrne ali prekliče prošnjo za zamenjavo termina (UZ-13)."""

    permission_classes = [IsAuthenticated]

    def post(self, request, swap_id: int):
        household, err = _require_household(request)
        if err:
            return err
        swap = get_object_or_404(
            ChoreSwapRequest.objects.select_related(
                'assignment__chore', 'requested_by', 'target_user'
            ),
            pk=swap_id,
            assignment__chore__household_id=household.id,
        )

        in_ser = SwapRespondSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)

        try:
            swap = respond_swap(
                swap_request=swap,
                acting_user=request.user,
                action=in_ser.validated_data['action'],
            )
        except DjangoValidationError as exc:
            return Response(
                {'detail': exc.messages[0] if exc.messages else str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        member_map = get_member_color_map(household.id)
        return Response(
            ChoreSwapRequestSerializer(
                swap, context={'request': request, 'member_map': member_map}
            ).data
        )


class DevSwitchUserView(APIView):
    """
    SAMO ZA LOKALNI RAZVOJ (DEBUG=True): omogoča hiter preklop med demo cimri
    (Zala, Luka, Ana, Nejc) za ročno testiranje kroženja in zamenjav brez
    dokončanega modula za prijavo (EP-1). V produkciji (DEBUG=False) vrne 404.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        if not settings.DEBUG:
            raise Http404()

        username = request.data.get('username')
        if not username:
            return Response(
                {'detail': 'Manjka uporabniško ime.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        user = get_object_or_404(User, username=username, is_active=True)
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        household = get_user_household(user)
        member_map = get_member_color_map(household.id) if household else {}
        return Response({
            'current_user': member_map.get(user.id),
            'household': {'id': household.id, 'name': household.name}
            if household
            else None,
            'members': list(member_map.values()),
        })


def chores_dev_preview(request):
    """
    Lokalni interaktivni predogled modula opravil (samo pri DEBUG=True),
    ki omogoča takojšnje testiranje v brskalniku proti pravemu Django API-ju
    tudi na računalniku brez nameščenega Node.js.
    """
    if not settings.DEBUG:
        raise Http404()

    # Če uporabnik v lokalnem predogledu še ni prijavljen, ga samodejno prijavi kot Zalo (demo).
    if not request.user.is_authenticated:
        demo_user = (
            User.objects.filter(username='zala', is_active=True).first()
            or User.objects.filter(is_active=True).order_by('id').first()
        )
        if demo_user:
            login(
                request,
                demo_user,
                backend='django.contrib.auth.backends.ModelBackend',
            )

    return render(request, 'chores/preview.html')
