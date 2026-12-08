# CimerKO

Spletna aplikacija za organizacijo skupnega bivanja v študentskih stanovanjih in domovih (UL FRI – Tehnologija programske opreme 2026/2027).

## Struktura projekta
- `backend/` – Django + Django REST Framework (REST API)
- `frontend/` – Vue.js 3 (Vite) + Tailwind CSS
- `docs/` – dokumentacija (uporabniške zgodbe, ER-diagram, zapisniki)

## Pravila dela z Gitom
1. Nikoli ne pushamo direktno na `main`.
2. Pred začetkom naloge potegni zadnje spremembe in naredi svojo vejo:
   `git checkout main && git pull`
   `git checkout -b feature/kratko-ime-naloge`
3. Ko končaš, pushaj vejo in na GitHubu odpri **Pull Request (PR)** proti `main`.
4. Vsaj **1 drug član** pregleda kodo in potrdi PR (*Approve*), šele nato se veja združi v `main`.