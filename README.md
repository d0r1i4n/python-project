Link direct catre proiect: https://github.com/d0r1i4n/python-project

# NEON CAVERNS

## Descriere

NEON CAVERNS este un joc 2D de tip top-down survival shooter, realizat in Python. Jucatorul exploreaza o pestera, se deplaseaza printre obstacole si trebuie sa supravietuiasca atacurilor unor valuri de inamici. Pentru fiecare inamic eliminat se pot obtine puncte si experienta, iar la cresterea nivelului jucatorul poate alege imbunatatiri pentru personaj.

Scopul jocului este sa rezisti cat mai mult, sa invingi boss-ul si sa obtii un scor cat mai mare. Jocul include mai multe niveluri de dificultate, mai multe tipuri de inamici, proiectile, butoaie explozive si o abilitate speciala numita NOVA.

## Limbaje si tehnologii

- Python 3
- Tkinter pentru fereastra jocului, interfata si desenarea elementelor pe Canvas
- Module Python standard: math, random, time, json si pathlib
- Git si GitLab pentru versionarea si colaborarea la proiect

Proiectul nu foloseste biblioteci externe care trebuie instalate separat.

## Rulare

Este necesara o instalare de Python 3. Tkinter este inclus de obicei in distributia Python; pe unele distributii Linux poate necesita instalare separata.

Deschideti un terminal in folderul proiectului si rulati:

```bash
python neon_caverns_simplified.py
```

Pe Windows se poate folosi si comanda:

```bash
py neon_caverns_simplified.py
```

Dupa pornire, jocul afiseaza meniul principal. De acolo se poate selecta dificultatea si incepe o partida.

## Controale

- WASD sau sagetile: deplasarea personajului
- Mouse: directionarea tintirii
- Click stanga tinut apasat: tragere
- Space: dash, pentru deplasare rapida si evitarea atacurilor
- Q: activarea abilitatii NOVA, atunci cand bara este incarcata
- P sau Escape: pauza si reluarea jocului
- Tastele 1, 2 si 3: selectarea dificultatii din meniul principal sau a unui upgrade la cresterea nivelului
- Click pe un upgrade: selectarea lui
- Enter: pornirea sau repornirea unei partide din ecranele corespunzatoare

Jocul salveaza automat cel mai bun scor si cel mai avansat val intr-un fisier local numit `.neon_caverns_simple_save.json`, in directorul utilizatorului.

## Contributia membrilor echipei

Contributiile sunt prezentate pe baza commit-urilor din repository, astfel incat impartirea sa corespunda istoricului real al proiectului.

Membrul 1 - Ionescu Ioan-Dorian:
- Configurarea initiala a proiectului si realizarea functiilor auxiliare folosite in mai multe parti ale jocului.
- Implementarea tipurilor de inamici, generarea lumii si a obstacolelor, precum si progresia valurilor.
- Realizarea desenarii lumii jocului si a personajelor.

Membrul 2 - Botezatu Marius:
- Implementarea entitatilor de baza ale jocului si a comenzilor de control pentru jucator.
- Realizarea mecanicilor de lupta si a ciclului de actualizare a jocului.
- Implementarea HUD-ului, a minimap-ului, a ecranului principal, a ecranelor de upgrade si a celor de final.
- Configurarea ferestrei, gestionarea evenimentelor de tastatura si mouse, tranzitiile dintre ecrane si functionalitatile de pauza/reluare.

Cei doi membri au contribuit la dezvoltarea incrementala a jocului, iar commit-urile au fost realizate separat in repository pentru a evidentia evolutia proiectului si responsabilitatile fiecaruia.

## Dificultati intampinate si rezolvarea lor

Una dintre dificultatile principale a fost realizarea interfetei in Tkinter. Spre deosebire de un joc construit cu un motor dedicat, elementele grafice trebuie desenate si actualizate manual pe un Canvas. Am organizat desenarea in metode separate, grupate intr-o clasa dedicata, pentru a putea modifica mai usor fiecare element si pentru a pastra logica jocului separata de partea vizuala.

O alta problema a fost gestionarea coordonatelor. Jucatorul si obiectele au pozitii in lumea jocului, dar mouse-ul si elementele interfetei folosesc coordonate raportate la fereastra. Am rezolvat aceasta diferenta prin conversia coordonatelor in functie de pozitia camerei, astfel incat tintirea si desenarea obiectelor sa ramana corecte in timpul deplasarii.

Coliziunile cu obstacolele au necesitat atentie, deoarece personajul nu trebuia sa treaca prin roci sau prin marginile hartii. Deplasarea este verificata separat pe axele X si Y, ceea ce permite personajului sa alunece pe langa obstacole in loc sa ramana blocat la primul contact. Pentru verificare este folosita si distanta dintre cercul personajului si dreptunghiul obstacolului.

A fost importanta si sincronizarea actualizarilor jocului. Daca miscarea ar depinde doar de numarul de cadre desenate, viteza ar putea varia in functie de performanta calculatorului. Am folosit timpul masurat intre doua actualizari si am limitat valoarea acestuia pentru a evita salturile mari atunci cand fereastra nu se actualizeaza la timp.

Pe masura ce au fost adaugate inamici, proiectile, pickup-uri si efecte, codul a devenit mai greu de urmarit. Am simplificat structura prin separarea responsabilitatilor in GameModel, GameRenderer si GameApp. Astfel, regulile jocului, desenarea si gestionarea comenzilor sunt tratate separat, iar erorile pot fi urmarite mai usor.

O ultima dificultate a fost pastrarea unei progresii echilibrate. Inamicii trebuiau sa devina treptat mai dificili, dar jucatorul trebuia sa aiba si posibilitatea de a deveni mai puternic. Am rezolvat acest lucru prin cresterea treptata a caracteristicilor inamicilor in functie de val si prin oferirea unor upgrade-uri care imbunatatesc atacul, viteza sau viata jucatorului.

## Structura generala a codului

- SaveData: incarca si salveaza scorul maxim si cel mai avansat val.
- Player, Enemy si celelalte clase de entitati: retin datele si comportamentul obiectelor din joc.
- World: genereaza obstacolele si gestioneaza coliziunile.
- GameModel: contine regulile, progresia, lupta si actualizarile jocului.
- GameRenderer: deseneaza lumea, personajele, interfata si meniurile.
- GameApp: gestioneaza fereastra, input-ul, schimbarea ecranelor si bucla principala.

