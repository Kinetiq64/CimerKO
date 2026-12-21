# Načrt modula urnika gospodinjskih opravil (EP-3) – CimerKO

**Aktivnost:** A 2.3 · **Izdelek:** IZ 2.3 · **Povezane zahteve:** `UZ-10`–`UZ-13`, `FZ-10`–`FZ-13`, `UZ-20`, `UZ-21`  
**Nosilec:** Sašo Rovtar  
**Namen dokumenta:** Podatkovni model (za vključitev v skupni ER-diagram pri Maksu), pravila algoritma krožnega dodeljevanja ter pogodba REST API (`/api/chores/`).

---

## 1. Podatkovni model (ER-diagram za integracijo v bazo)

Modul uporablja 4 tabele z jasnimi povezavami na `User` in `Household`:

```mermaid
erDiagram
    HOUSEHOLD ||--o{ CHORE : "vsebuje"
    USER ||--o{ CHORE : "ustvari (created_by)"
    CHORE ||--o{ CHORE_PARTICIPANT : "ima vrstni red"
    USER ||--o{ CHORE_PARTICIPANT : "sodeluje"
    CHORE ||--o{ CHORE_ASSIGNMENT : "ima izmene"
    USER ||--o{ CHORE_ASSIGNMENT : "zadolzen (assigned_to)"
    USER ||--o{ CHORE_ASSIGNMENT : "opravil (completed_by)"
    CHORE_ASSIGNMENT ||--o{ CHORE_SWAP_REQUEST : "prosnje za zamenjavo"
    USER ||--o{ CHORE_SWAP_REQUEST : "prosi / potrjuje"

    CHORE {
        bigint id PK
        bigint household_id FK "Izolacija po gospodinjstvu"
        varchar title "Naziv opravila (max 120)"
        text description "Kratek opis (neobvezno)"
        varchar recurrence "daily | weekly | biweekly | monthly"
        datetime start_due_at "Zacetni rok"
        boolean is_active "Mehka deaktivacija brez izgube zgodovine"
        boolean auto_include_new_members "Samodejno dodajanje novih clanov"
        bigint created_by_id FK
        datetime created_at
        datetime updated_at
    }

    CHORE_PARTICIPANT {
        bigint id PK
        bigint chore_id FK
        bigint user_id FK
        int position "Krozni vrstni red (0, 1, 2, ...)"
        boolean is_active "False ob odhodu clana"
    }

    CHORE_ASSIGNMENT {
        bigint id PK
        bigint chore_id FK
        bigint assigned_to_id FK "Kdo je trenutno zadolzen"
        int rotation_index "Polozaj v kroznem redu (neodvisen od zamenjav)"
        datetime due_at "Rok izvedbe izmene"
        varchar status "pending | completed | skipped"
        datetime completed_at "Casovni zig potrditve"
        bigint completed_by_id FK "Kdo je oznacil kot opravljeno"
        varchar note "Opomba ob potrditvi"
        datetime created_at
    }

    CHORE_SWAP_REQUEST {
        bigint id PK
        bigint assignment_id FK
        bigint requested_by_id FK
        bigint target_user_id FK
        varchar message "Razlog prosnje (neobvezno)"
        varchar status "pending | accepted | rejected | cancelled"
        datetime created_at
        datetime resolved_at
    }
```

### Integracija z bodočim modulom gospodinjstev (Maks)
Dokler aplikacija `households` še ni zmergana v `main`, modul `chores` uporablja vmesnik v `backend/chores/household_bridge.py` (ki začasno uporablja vgrajeni `django.contrib.auth.models.Group` kot skupino gospodinjstva).  
Ko Maks zmerga `households.Household`, se prilagodi zgolj datoteka `household_bridge.py` (in po želji doda tuj ključ `ForeignKey('households.Household')` na `Chore.household_id`), brez spreminjanja logike opravil ali API-ja.

---

## 2. Pravila algoritma krožnega dodeljevanja (`backend/chores/services.py`)

1. **Urejen krožni vrstni red:** Vsako opravilo ima seznam aktivnih udeležencev (`ChoreParticipant`), urejen po `position`.
2. **Prehod na naslednjega člana ob potrditvi (`UZ-11`, `UZ-12`):**
   - Ob kliku na *Označi kot opravljeno* se trenutni `ChoreAssignment` zaključi (`status='completed'`, `completed_at=now`, `completed_by=user`).
   - Naslednji udeleženec se določi iz `rotation_index` trenutne izmene: `(rotation_index + 1) % len(active_participants)`.
   - Nov rok `due_at` se izračuna iz prejšnjega roka in intervala (`daily`: +1 dan, `weekly`: +7 dni, `biweekly`: +14 dni, `monthly`: +1 koledarski mesec z varnim omejevanjem konca meseca, npr. 31. jan → 28./29. feb).
3. **Zamenjava termina brez porušitve krožnega reda (`UZ-13`):**
   - Ko ciljni sostanovalec potrdi `ChoreSwapRequest`, se na izmeni posodobi le `assigned_to = target_user`, polje `rotation_index` pa ostane nespremenjeno.
   - Naslednji cikel zato še vedno nadaljuje pravični osnovni vrstni red.
4. **Prihod ali odhod člana (`UZ-11`):**
   - `sync_member_added(household_id, user_id)`: novega člana samodejno pripne na konec vrstnega reda aktivnih opravil z `auto_include_new_members=True`.
   - `sync_member_removed(household_id, user_id)`: označi udeležbo kot neaktivno in morebitne odprte (`pending`) izmene tega člana samodejno prerazporedi na naslednjega aktivnega člana, pri čemer celotna pretekla zgodovina (`completed`) ostane nedotaknjena.
5. **Mehka deaktivacija (`UZ-10`):**
   - Brisanje (`DELETE /api/chores/<id>/`) nastavi `is_active=False` in ukine odprte izmene, zgodovina opravljenih izmen pa se v celoti ohrani.
6. **Statusi in opomniki (`UZ-12`, `UZ-13`):**
   - Status `Zamuja` (`overdue`) se izračunava sproti (`status == 'pending' and due_at < now`).
   - Opravilo sproži opomnik (`is_due_soon`), ko je `pending` in rok poteče v naslednjih 24 urah (ali že zamuja).

---

## 3. Pogodba REST API (`/api/chores/`)

Vse končne točke zahtevajo prijavljenega uporabnika in strogo preverjajo pripadnost gospodinjstvu (`NFZ-05` / `UZ-21` – dostop do tujega gospodinjstva vrne `403` ali `404`).

| Metoda | Pot | Namen |
| :--- | :--- | :--- |
| `GET` | `/api/chores/context/` | Trenutni uporabnik, gospodinjstvo in seznam članov gospodinjstva |
| `GET` | `/api/chores/` | Aktivna opravila s trenutno izmeno, statusom (`Prihaja`/`Zamuja`), naslednjim članom in opomniki (`?mine=1`, `?include_inactive=1`) |
| `POST` | `/api/chores/` | Ustvarjanje novega ponavljajočega opravila in prve izmene |
| `GET` | `/api/chores/<id>/` | Podrobnosti posameznega opravila |
| `PATCH` | `/api/chores/<id>/` | Urejanje opravila (naziv, opis, ponavljanje, udeleženi člani, aktivnost) brez izgube zgodovine |
| `DELETE` | `/api/chores/<id>/` | Deaktivacija opravila brez izgube zgodovine opravljenih izmen |
| `POST` | `/api/chores/assignments/<id>/complete/` | Potrditev opravila z enim klikom + samodejno ustvarjanje naslednje izmene |
| `GET` | `/api/chores/history/` | Kronološka zgodovina opravljenih opravil in statistika opravljenih nalog na člana |
| `GET` | `/api/chores/reminders/` | Opravila z rokom v naslednjih 24 urah in zapadla opravila |
| `GET` | `/api/chores/swaps/` | Aktivne in nedavne prošnje za zamenjavo termina v gospodinjstvu |
| `POST` | `/api/chores/assignments/<id>/swap/` | Pošiljanje prošnje za zamenjavo termina drugemu članu |
| `POST` | `/api/chores/swaps/<id>/respond/` | Potrditev (`accept`), zavrnitev (`reject`) ali preklic (`cancel`) prošnje za zamenjavo |
