"""
Vmesnik za ločevanje podatkov po gospodinjstvih (NFZ-05 / UZ-21).

Dokler modul `households` (Maks) še ni zmergan v `main`, se za predstavitev
gospodinjstva začasno uporablja vgrajeni Django `Group` (vsak uporabnik je
član svoje skupine gospodinjstva). Ko bo modul `households` na voljo, je
treba prilagoditi zgolj funkcije v tej datoteki.
"""

from dataclasses import dataclass
from typing import Optional

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

User = get_user_model()

AVATAR_COLORS = [
    'bg-teal-600',
    'bg-blue-500',
    'bg-violet-500',
    'bg-amber-500',
    'bg-rose-500',
    'bg-emerald-600',
]


@dataclass(frozen=True)
class HouseholdInfo:
    id: int
    name: str


def get_user_household(user) -> Optional[HouseholdInfo]:
    """Vrne aktivno gospodinjstvo prijavljenega uporabnika ali None."""
    if not user or not user.is_authenticated:
        return None
    group = user.groups.order_by('id').first()
    if not group:
        return None
    return HouseholdInfo(id=group.id, name=group.name)


def get_household_members(household_id: int):
    """Vrne QuerySet vseh aktivnih uporabnikov v podanem gospodinjstvu."""
    return (
        User.objects.filter(groups__id=household_id, is_active=True)
        .order_by('id')
        .distinct()
    )


def user_in_household(user, household_id: int) -> bool:
    """Preveri, ali uporabnik pripada podanemu gospodinjstvu."""
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(id=household_id).exists()


def format_member_dict(user, index: int = 0) -> dict:
    """Oblikuje predstavitev člana gospodinjstva za REST API in frontend."""
    display_name = (user.first_name or user.username).strip()
    full_name = f'{user.first_name} {user.last_name}'.strip() or display_name
    initials = display_name[:1].upper() if display_name else '?'
    color = AVATAR_COLORS[index % len(AVATAR_COLORS)]
    return {
        'id': user.id,
        'username': user.username,
        'name': display_name,
        'full_name': full_name,
        'initials': initials,
        'color': color,
    }


def get_member_color_map(household_id: int) -> dict[int, dict]:
    """Vrne slovar {user_id: member_dict} s konsistentnimi barvami avatarjev."""
    members = list(get_household_members(household_id))
    return {u.id: format_member_dict(u, idx) for idx, u in enumerate(members)}


def ensure_group_household(name: str) -> Group:
    """Pomožna funkcija za teste in demo podatke: ustvari ali vrne Group."""
    group, _ = Group.objects.get_or_create(name=name)
    return group
