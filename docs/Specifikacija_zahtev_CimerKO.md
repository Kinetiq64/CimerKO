# Specifikacija zahtev (SRS) – CimerKO

**Projekt:** CimerKO – Spletna aplikacija za organizacijo skupnega bivanja v študentskih stanovanjih in domovih  
**Predmet:** Tehnologija programske opreme (UL FRI, 2026/2027)  
**Izdelek:** IZ 1.1 – Specifikacija zahtev (Aktivnost A 1.1)  
**Povezana naloga:** GitHub Issue #12  
**Različica:** 1.0 (16. december 2026)  
**Avtor / nosilec zaključka:** Sašo Rovtar (ekipa: Žan Mark Marinac, Zala Benko, Nik Furlan, Maks Rozman, Sašo Rovtar)

---

## 1. Namen in obseg dokumenta

Ta dokument dopolnjuje in zaključuje izdelek **IZ 1.1 (Specifikacija zahtev)** po priporočilih standarda **ISO/IEC/IEEE 29148**. Zajema pregled obstoječih rešitev, slovar pojmov, diagram primerov uporabe, strukturiran seznam funkcionalnih in nefunkcionalnih zahtev ter tehnične omejitve sistema.

Podrobni opisi vseh 21 uporabniških zgodb z ocenami zahtevnosti (SP) in sprejemnimi kriteriji so zbrani v spremljevalnem dokumentu [`Uporabniske_zgodbe_CimerKO.pdf`](./Uporabniske_zgodbe_CimerKO.pdf).

### Povezani dokumenti v mapi `docs/`
* [`Uporabniske_zgodbe_CimerKO.pdf`](./Uporabniske_zgodbe_CimerKO.pdf) – 6 funkcionalnih sklopov (Epic), 21 uporabniških zgodb (`UZ-01`–`UZ-21`), MoSCoW prioritete in sprejemni kriteriji.
* [`Diagram_primerov_uporabe_CimerKO.pdf`](./Diagram_primerov_uporabe_CimerKO.pdf) / [`Diagram_primerov_uporabe_CimerKO.png`](./Diagram_primerov_uporabe_CimerKO.png) – UML diagram primerov uporabe, usklajen z `UZ-01`–`UZ-21`.
* [`figma/`](./figma/) – 20 zaslonov uporabniškega vmesnika (mobilna in namizna različica).

---

## 2. Slovar pojmov (Glosar)

| Pojem | Pomen v sistemu CimerKO |
| :--- | :--- |
| **Gospodinjstvo** | Virtualni skupni prostor študentskega stanovanja ali sobe, znotraj katerega so vsi podatki (stroški, opravila, nakupi, obvestila) strogo ločeni od drugih gospodinjstev. |
| **Član gospodinjstva** | Prijavljen uporabnik, vključen v gospodinjstvo, ki uporablja vse štiri funkcionalne module. |
| **Skrbnik gospodinjstva** | Član, ki je gospodinjstvo ustvaril (ali prejel skrbniške pravice). Poleg vseh pravic člana upravlja povabilne kode, članstvo in hišna pravila. |
| **Neto stanje** | Razlika med zneskom, ki ga je član plačal za skupne stroške, in vsoto njegovih deležev (plus prejete/poslane poravnave). Vsota neto stanj vseh članov v gospodinjstvu je vedno `0,00 €`. |
| **Minimalna poravnava** | Predlagan seznam nakazil (`Kdo → Komu → Znesek`) za izravnavo dolgov s kvečjemu `N − 1` nakazili za `N` članov z neničelnim stanjem. |
| **Ponavljajoče opravilo** | Gospodinjska naloga (npr. čiščenje kuhinje) z določenim intervalom (dnevno, tedensko, dvotedensko, mesečno) in seznamom udeleženih članov. |
| **Izmena opravila** | Konkretna časovna dodelitev opravila enemu članu z določenim rokom izvedbe in statusom (aktivno, opravljeno, zapadlo). |

---

## 3. Pregled obstoječih rešitev in njihovih omejitev

V okviru analize zahtev (A 1.1) smo pregledali orodja, ki jih študenti najpogosteje uporabljajo pri skupnem bivanju:

| Rešitev | Kaj pokriva | Glavne pomanjkljivosti za študentska gospodinjstva |
| :--- | :--- | :--- |
| **Klepetalniki (Messenger, WhatsApp) + listki** | Hitro obveščanje | Dogovori, zneski in roki se hitro izgubijo med ostalimi sporočili; ni samodejnega izračuna dolgov ali kroženja opravil. |
| **Google Sheets / Excel** | Ročna evidenca stroškov in opravil | Zamuden vnos na telefonu, pogoste napake pri formulah, brez opomnikov in brez enotnega toka nakup → strošek. |
| **Splitwise** | Delitev skupnih stroškov | Brezplačna različica omejuje vnos na **4 stroške na dan** in vsebuje oglase; ne pokriva opravil, nakupovalnega seznama ali koledarja. |
| **Todoist** | Seznami opravil | Ni prilagojen krožnemu razporejanju med sostanovalci in nima delitve stroškov. |
| **Flatify** | Več področij sobivanja | Omejitve naprednih funkcij v plačljivih paketih, manj prilagojen slovenskemu študentskemu okolju. |

**Ključna prednost CimerKO:** enotna, brezplačna in odzivna spletna aplikacija brez dnevne omejitve vnosov, ki združuje vse 4 glavne potrebe ter neposredno povezuje nakupovalni seznam z delitvijo stroškov.

---

## 4. Diagram primerov uporabe (UML)

Spodnji diagram povzema vse akterje (`Neregistriran uporabnik`, `Član gospodinjstva`, `Skrbnik gospodinjstva` in sistemski akter `Časovnik opomnikov`) ter primere uporabe s povezavami na uporabniške zgodbe (`UZ-01`–`UZ-21`):

![Diagram primerov uporabe – CimerKO](./Diagram_primerov_uporabe_CimerKO.png)

*(Različica v visoki ločljivosti za tisk: [`Diagram_primerov_uporabe_CimerKO.pdf`](./Diagram_primerov_uporabe_CimerKO.pdf).)*

---

## 5. Funkcionalne zahteve in matrika sledljivosti

Prioritete so določene po metodi **MoSCoW** (`M` – *Must have*, `S` – *Should have*, `C` – *Could have*). Vseh **17 Must have** zahtev tvori obvezni MVP.

### 5.1 Uporabniški računi in gospodinjstva (EP-1 · A 2.1)

| ID | Funkcionalna zahteva | Povezana UZ | Prioriteta |
| :--- | :--- | :---: | :---: |
| **FZ-01** | Sistem omogoča registracijo z imenom/vzdevkom, unikatnim e-poštnim naslovom in geslom (najmanj 8 znakov) ter varno prijavo in odjavo. | UZ-01 | **M** |
| **FZ-02** | Prijavljen uporabnik lahko ustvari novo virtualno gospodinjstvo (ime, opcijski opis) in s tem samodejno postane njegov skrbnik. | UZ-02 | **M** |
| **FZ-03** | Skrbnik lahko generira, kopira in po potrebi ponastavi unikatno povabilno kodo/povezavo; drugi uporabnik se z veljavno kodo pridruži gospodinjstvu. | UZ-03 | **M** |
| **FZ-04** | Član lahko uredi ime/geslo, zapusti gospodinjstvo (z opozorilom ob odprtih dolgovih) ali izbriše račun z anonimizacijo osebnih podatkov (GDPR); skrbnik lahko odstrani člana. | UZ-04 | **S** |

### 5.2 Skupni stroški in poravnava dolgov (EP-2 · A 2.2)

| ID | Funkcionalna zahteva | Povezana UZ | Prioriteta |
| :--- | :--- | :---: | :---: |
| **FZ-05** | Član lahko vnese skupni strošek (opis, pozitiven znesek na 2 decimalki, datum, kategorija, plačnik) z enako ali ročno poljubno delitvijo med izbrane člane (brez dnevne omejitve vnosov). | UZ-05 | **M** |
| **FZ-06** | Sistem prikazuje kronološko zgodovino stroškov s filtriranjem (plačnik, kategorija, obdobje) ter omogoča urejanje in brisanje s potrditvijo in takojšnjim preračunom stanj. | UZ-06 | **M** |
| **FZ-07** | Sistem samodejno izračuna neto stanje vsakega člana (vsota vedno `0,00 €`) in predlaga minimalni nabor nakazil (največ `N − 1` nakazil za `N` članov z neničelnim stanjem). | UZ-07 | **M** |
| **FZ-08** | Član lahko z enim klikom označi poravnavo dolga (celotno ali delno), jo zapiše v zgodovino ter po potrebi razveljavi pomoten vnos. | UZ-08 | **M** |
| **FZ-09** | Sistem prikazuje mesečni povzetek skupnih stroškov po kategorijah ter lasten mesečni delež uporabnika. | UZ-09 | **C** |

### 5.3 Urnik gospodinjskih opravil (EP-3 · A 2.3)

| ID | Funkcionalna zahteva | Povezana UZ | Prioriteta |
| :--- | :--- | :---: | :---: |
| **FZ-10** | Član lahko doda, uredi ali deaktivira ponavljajoče opravilo (naziv, opis, interval: dnevno/tedensko/dvotedensko/mesečno, začetni rok, udeleženi člani) brez izgube pretekle zgodovine. | UZ-10 | **M** |
| **FZ-11** | Sistem samodejno krožno dodeljuje naslednje izmene po vrstnem redu ter dosledno prilagodi kroženje ob prihodu ali odhodu člana gospodinjstva. | UZ-11 | **M** |
| **FZ-12** | Član lahko z enim klikom označi opravilo kot opravljeno (zabeleži se čas in izvajalec), pregleda zgodovino ter statistiko opravljenih nalog na člana; zapadla opravila so vizualno poudarjena. | UZ-12 | **M** |
| **FZ-13** | Sistem izpostavi opravila z rokom v naslednjih 24 urah (opomnik) in omogoči prošnjo ter potrditev zamenjave termina med dvema članoma brez porušitve nadaljnjega krožnega reda. | UZ-13 | **S** |

### 5.4 Skupni nakupovalni seznam (EP-4 · A 2.4)

| ID | Funkcionalna zahteva | Povezana UZ | Prioriteta |
| :--- | :--- | :---: | :---: |
| **FZ-14** | Član lahko hitro doda, uredi ali izbriše izdelek na skupnem nakupovalnem seznamu (naziv, neobvezno količina in opomba), pri čemer se seznam sprotno posodablja vsem članom. | UZ-14 | **M** |
| **FZ-15** | Član lahko na mobilni napravi z enim klikom označi izdelek kot kupljen (premakne se v razdelek *Kupljeno* z navedbo kupca), ga vrne med aktivne ali počisti kupljene izdelke. | UZ-15 | **M** |
| **FZ-16** | Kupljene izdelke je mogoče z akcijo *Pretvori v strošek* neposredno prenesti v predizpolnjen obrazec za nov strošek (EP-2) in jih po shranjevanju označiti kot obračunane. | UZ-16 | **M** |

### 5.5 Oglasna deska, hišna pravila in koledar (EP-5 · A 2.4)

| ID | Funkcionalna zahteva | Povezana UZ | Prioriteta |
| :--- | :--- | :---: | :---: |
| **FZ-17** | Član lahko objavi, uredi ali izbriše kratko obvestilo na oglasni deski ter pripne pomembna obvestila na vrh (*Pin*); najnovejša/pripeta obvestila so vidna tudi na nadzorni plošči. | UZ-17 | **M** |
| **FZ-18** | Skrbnik lahko ureja in posodablja stalna hišna pravila gospodinjstva (z zabeleženim datumom zadnje spremembe), ki so vedno vidna vsem članom. | UZ-18 | **S** |
| **FZ-19** | Član lahko vnaša, ureja in pregleduje dogodke in roke položnic v skupnem koledarju (mesečni pogled in seznam prihajajočih dogodkov z barvnimi oznakami po tipu, vključno z roki opravil). | UZ-19 | **M** |

---

## 6. Nefunkcionalne zahteve (EP-6)

| ID | Kategorija | Zahteva in merljivi kriterij | Povezava |
| :--- | :--- | :--- | :---: |
| **NFZ-01** | **Mobilna uporabnost** | Vmesnik sledi pristopu *mobile-first* in se brez vodoravnega drsenja ali prekrivanja prilagaja zaslonom od širine `360 px` do namiznih monitorjev. | UZ-20 |
| **NFZ-02** | **Hitrost uporabe** | Ključni uporabniški tokovi (vnos stroška, označitev kupljenega izdelka, potrditev opravila) zahtevajo največ **3 interakcije** z začetnega zaslona. | UZ-20 |
| **NFZ-03** | **Jezik in berljivost** | Celoten uporabniški vmesnik in obvestila o napakah so v jasni slovenščini z ustreznim barvnim kontrastom za dobro berljivost na mobilnih zaslonih. | UZ-20 |
| **NFZ-04** | **Varnost gesel in prenosa** | Gesla se shranjujejo izključno v kriptografsko zgoščeni obliki (Django PBKDF2/Argon2); produkcijska komunikacija poteka izključno prek šifrirane povezave **HTTPS**. | UZ-01, OWASP |
| **NFZ-05** | **Izolacija podatkov** | Vsaka končna točka REST API preverja avtentikacijo in pripadnost ciljnemu gospodinjstvu; poskus dostopa do tujih virov vrne `403 Forbidden` ali `404 Not Found`. | UZ-21, OWASP |
| **NFZ-06** | **Zaščita pred ranljivostmi** | Vsi vnosi so strežniško validirani in zaščiteni pred SQL injection, XSS in CSRF; prijava ob napaki ne razkriva, ali e-poštni naslov obstaja v bazi. | UZ-01, UZ-21 |
| **NFZ-07** | **Skladnost z GDPR** | Zbirajo se le nujni osebni podatki (ime/vzdevek, e-pošta, zgoščeno geslo), brez zunanjih oglasnih sledilnikov; ob izbrisu računa se osebni podatki izbrišejo/anonimizirajo. | UZ-04, GDPR |
| **NFZ-08** | **Finančna natančnost** | Vsi zneski se hranijo in računajo z decimalno natančnostjo (tip `Decimal`, 2 decimalni mesti, nikoli `float`); delitve ne smejo izgubiti ali dodati centa. | UZ-05, UZ-07 |
| **NFZ-09** | **Odzivnost sistema** | Standardni API zahtevki se ob običajni obremenitvi (študentska gospodinjstva z 2–10 člani) zaključijo v manj kot `500 ms`. | A 3.1 |
| **NFZ-10** | **Združljivost** | Aplikacija deluje v zadnjih različicah sodobnih brskalnikov (Chrome, Firefox, Edge, Safari – mobilno in namizno). | A 3.1 |
| **NFZ-11** | **Zanesljivost in namestitev** | Aplikacija teče v zabojnikih Docker s samodejnim posodabljanjem iz veje `main` (če gradnja ne uspe, ostane aktivna prejšnja različica) in rednim varnostnim kopiranjem baze. | A 3.2 |
| **NFZ-12** | **Vzdrževalnost in testiranje** | Koda se razvija prek Pull Requestov na GitHubu z obveznim pregledom kode; ključna poslovna logika (poravnave dolgov, kroženje opravil) je pokrita z avtomatiziranimi enotskimi testi. | A 2.1–A 3.1 |

---

## 7. Tehnične omejitve, predpostavke in izven obsega

### Potrjen tehnološki sklad (usklajen z repozitorijem)
* **Odjemalec (Frontend):** Vue 3 (Vite) + Tailwind CSS
* **Strežnik (Backend):** Python – Django + Django REST Framework (REST API)
* **Podatkovna baza:** PostgreSQL v produkciji, SQLite za hiter lokalni razvoj
* **Okolje in namestitev:** Docker + Nginx, samodejni deploy na `https://cimerko.furlanov.com`

### Izven obsega prve različice (*Won't have*)
* **Samodejno optično branje računov (OCR):** prednost ima hiter ročni vnos in pretvorba z nakupovalnega seznama.
* **Neposredna bančna / Flik / SEPA integracija:** aplikacija izračuna minimalne poravnave in beleži plačila, samo nakazilo uporabniki izvedejo izven sistema.
* **Domorodne mobilne aplikacije (iOS / Android):** pokrito z enotno odzivno spletno aplikacijo (*mobile-first*).
* **Izvoz podatkov v CSV/PDF poročila:** ni del zahtev prve 40-dnevne različice.

---

## 8. Merila za zaključek faze zahtev (M1)

* [x] Uporabniške vloge in 21 uporabniških zgodb s sprejemnimi kriteriji (`Uporabniske_zgodbe_CimerKO.pdf`)
* [x] UML diagram primerov uporabe usklajen z zgodbami (`Diagram_primerov_uporabe_CimerKO.pdf` / `.png`)
* [x] Matrika funkcionalnih zahtev (`FZ-01`–`FZ-19`) in merljivih nefunkcionalnih zahtev (`NFZ-01`–`NFZ-12`)
* [x] Analiza obstoječih rešitev, glosar pojmov in jasna meja obsega (*Won't have*)
