# CimerKO

Spletna aplikacija za organizacijo skupnega bivanja v študentskih stanovanjih in domovih (UL FRI, Tehnologija programske opreme 2026/2027).

Live: https://cimerko.furlanov.com

- `/` Vue frontend
- `/api/` Django API
- `/admin/` Django admin

## Struktura

- `backend/` Django + Django REST Framework
- `frontend/` Vue 3 (Vite) + Tailwind CSS
- `docs/` user storyji, ER-diagram, zapisniki

## Lokalni setup

Rabiš Python 3.15 in Node.js 26.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver     # http://localhost:8000
```

```bash
cd frontend
npm install
npm run dev                    # http://localhost:5173
```

Backend lokalno teče na SQLite, tako da ni treba nič setupat. Vite requeste na `/api`, `/admin` in `/static` proxya na Django.

## Deploy

Server vsake 2 minute pogleda, če je na `main` nov commit, in ga sam deploya na https://cimerko.furlanov.com. Migracije se poženejo same. Če build faila, ostane gor prejšnja verzija.

## Git workflow

1. Direktno na `main` se ne da pushat (GitHub to blokira), vse gre prek PR-ja.
2. Preden začneš, pullaj `main` in naredi svoj branch:
   `git checkout main && git pull`
   `git checkout -b feature/kratko-ime-taska`
3. Ko končaš, pushaj branch, na GitHubu odpri PR v `main` in ga mergaj.
