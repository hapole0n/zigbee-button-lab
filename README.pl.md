[English](README.md) | Polski

# zigbee-button-lab

![Mieszkanie w nocy widziane z góry. List leci od przycisku przez lampę w przedpokoju do bramy i z powrotem, a lampa przy łóżku świeci na niebiesko. Potem lampa w przedpokoju traci zasilanie, kolejne listy giną i sieć znajduje nową drogę przez dwie inne lampy. W rogu zdjęcie niebieskiej lampy z zajęć](docs/assets/banner.webp)

**Na zajęciach nasz przycisk sterował przez bramę lampą i przekaźnikiem, ale nie nagraliśmy żadnej ramki radiowej. Dlatego sieć i ramki na tej stronie są symulacją. Ich budowa odpowiada publicznym standardom (IEEE 802.15.4 i Zigbee), jest odtworzona z wiedzy, a nie z nagrania, i nie była porównana z prawdziwą siecią.**

![Sieć się naprawia: dwa naciśnięcia bez skutku, przy trzecim przycisk znajduje nowego sąsiada i po 855 ms lampa przy łóżku świeci na niebiesko](docs/assets/heal.webp)

[![CI](https://github.com/hapole0n/zigbee-button-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/zigbee-button-lab/actions/workflows/ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

Inteligentna lampa przekazuje też wiadomości swoich sąsiadów. Ktoś gasi ją wyłącznikiem na ścianie i przestaje działać przycisk w sąsiednim pokoju. To repozytorium pokazuje, dlaczego tak się dzieje, ile czasu sieć potrzebuje na naprawę i co pomaga.

W 938 losowych mieszkaniach z cegły w symulacji lampa obok przycisku straciła zasilanie. **Przycisk, który od razu szuka nowego sąsiada, zapala światło po 0,72 s. Taki, który szuka dopiero po trzecim niepowodzeniu, potrzebuje trzech naciśnięć, czyli 4,7 s, jeśli ktoś naciska co 2 sekundy (założenie). Ten, który nigdy nie szuka, już nie zadziała, choć w każdym z tych mieszkań była inna droga.** Przycisk sparowany przy inteligentnym gniazdku, które przekazuje wiadomości tak jak lampa, niczego nie zauważył.

To, co przycisk robi po zgubionej wiadomości, jest założeniem, dlatego porównanych jest kilka rodzajów przycisków.

![Zdjęcie stanowiska: lampa świecąca na niebiesko, telefon, biała brama, przekaźnik i panel z sześcioma lampkami](docs/assets/stand.jpg)

To jest część prawdziwa: laboratorium 5 z systemów zarządzania budynkiem, 14 grudnia 2026. Kliknięcie włączało światło niebieskie, dwukrotne kliknięcie ciepłe białe, a długie naciśnięcie gasiło lampę.

## Dlaczego przycisk przestaje działać

Przycisk ma małą baterię, więc śpi. Naciśnięcie go budzi, wtedy rozmawia z jednym sąsiadem, czyli z rodzicem, i zasypia. Lampy są zasilane z sieci, dlatego nie śpią i przekazują cudze wiadomości.

1. Rodzic musi potwierdzić każdą wiadomość (ACK), i to w ciągu milisekundy. Lampa bez zasilania nie potwierdza niczego.
2. Przycisk powtarza wiadomość trzy razy i rezygnuje, w filmie po 28 ms. Nikt nie dowiaduje się, że lampy już nie ma.
3. Pozostałe lampy same znajdują nowe drogi. Przycisk potrzebuje nowego rodzica, a o tym, kiedy zacznie go szukać, decyduje producent.

Trzecie naciśnięcie z filmu, krok po kroku:

| Czas | Co się dzieje |
|---|---|
| 0 do 34 ms | cztery wywołania zgaszonej lampy w przedpokoju |
| 34 do 172 ms | przycisk nasłuchuje, odpowiada trzech sąsiadów |
| 172 do 675 ms | dołącza do lampy w sypialni (rejoin), z tego 492 ms to stały czas oczekiwania |
| 680 do 702 ms | lampa w sypialni zna jeszcze starą drogę i też cztery razy wywołuje przedpokój |
| 702 do 799 ms | pyta wszystkich o drogę (route request), odpowiedź przychodzi przez kuchnię |
| 799 do 855 ms | wiadomość do bramy, 40 ms na jej decyzję (założone), polecenie dla lampy |

Potem kliknięcie znowu potrzebuje 65 ms. Meble w filmie to losowanie numer 4, wybrane dlatego, że nowa droga jest w nim dość długa, żeby ją zobaczyć. W 266 z 400 losowań lampa w sypialni sięgała bezpośrednio do bramy, w 129 przez kuchnię, a w 5 pierwsze naciśnięcie nie znalazło drogi.

```mermaid
flowchart LR
    B[przycisk, śpi] -- "4 próby" --> H[lampa w przedpokoju, bez zasilania]
    B -. "nowy rodzic" .-> L[lampa w sypialni]
    L -. "nowa droga" .-> K[lampa w kuchni]
    K --> G[brama]
    G --> K --> L
```

## Co pomaga

![To samo symulowane mieszkanie trzy razy, w czasie rzeczywistym. Pierwszy przycisk nie działa już nigdy, drugi działa od trzeciego naciśnięcia, trzeci, sparowany przy inteligentnym gniazdku, działa od razu](docs/assets/help.webp)

Ten film jest w czasie rzeczywistym. W tabeli są mediany z tych samych losowych mieszkań, z jednym naciśnięciem co 2 sekundy (założenie). „Już nigdy” oznacza brak światła w dziesięciu naciśnięciach.

| Przycisk | Pierwsze naciśnięcie | Światło po | Już nigdy, cegła | Już nigdy, beton |
|---|---|---|---|---|
| szuka od razu | działa, ale późno | 0,72 s | 0 z 938 | 12 z 945 |
| szuka po trzech naciśnięciach | nic | 4,7 s | 0 z 938 | 12 z 945 |
| nie szuka | nic | nigdy | 938 z 938 | 945 z 945 |
| nie szuka, ale sparowany przy inteligentnym gniazdku | działa | 0,06 s | 0 z 938 | 6 z 950 |

- **Nie odcinaj lampie zasilania.** Przyklej przycisk na wyłączniku ściennym albo zasłoń wyłącznik.
- **Paruj przycisk obok czegoś, co ma zasilanie zawsze:** przy inteligentnym gniazdku albo przy bramie. Zgaszona lampa nie jest wtedy jego rodzicem, a reszta sama znajdzie nową drogę.
- **Nie buduj sieci z dwóch lamp.** W mieszkaniach z betonu z dwiema inteligentnymi lampami 19,4 % przycisków nie zadziałało już nigdy, z czterema 4,0 %, z sześcioma 0,8 %. To przyciski, które szukają po trzech naciśnięciach.

![Udział przycisków, które już nigdy nie działają, dla dwóch do sześciu lamp: od 19 do 1 procenta w mieszkaniu z betonu i od 22 do 2 procent w domu z cegły. Z jednym inteligentnym gniazdkiem więcej wszędzie jest niższy](docs/assets/lamps.png)

Słupki błędów na wykresie obejmują tylko losowy wybór mieszkań. Więcej zależy od założonych wartości: przy ścianie 12 albo 18 dB zamiast 15 dB z 19,4 % robi się 13,3 albo 25,7 %, a przy większym szumie (-90 zamiast -96 dBm) 25,8 %.

Jeśli zasilanie traci lampa, która nie jest rodzicem, przycisk prawie tego nie zauważa: w mieszkaniach z cegły od razu (światło w mniej niż pół sekundy) działało 917 z 917 przycisków, w betonie 910 z 926. Kłopot bierze się z utraty rodzica, bo drogi między lampami naprawiają się same.

Przycisk może też uważać, że wszystko jest w porządku, kiedy nie jest. Sąsiad potwierdza każdą wiadomość, nawet jeśli sam nie ma drogi do bramy. W mieszkaniach z betonu z trzema lampami to był powód w 13 z 75 przypadków, w których przycisk nie zadziałał już nigdy, choć dobre połączenia istniały. Przycisk, który czeka na odpowiedź z bramy, nie miał ani jednego takiego przypadku.

## Jedno kliknięcie bajt po bajcie

![48 bajtów jednego kliknięcia, warstwy podświetlają się po kolei, potem klucz otwiera zaszyfrowaną część](docs/assets/frame.webp)

Jedno kliknięcie ma 48 bajtów i trwa w eterze 1,7 ms. Trzy bajty mówią, co zrobić. Pozostałe 45 służy drodze i bezpieczeństwu: 11 jednemu skokowi, 8 całej drodze, 18 to licznik, adres i podpis, a 8 wskazuje część urządzenia.

```
$ beelab frame toggle
61 88 2F 62 1A 07 3C 21 5B 48 02 00 00 21 5B 1E 90 28 01 00 00 00 01 00 ...
MAC    5 07 3C                    next hop       0x3C07               who has to receive this frame now
NWK   11 00 00                    to             0x0000               the bridge, always 0x0000
ZCL   41 47                       command        0x02                 toggle
```

Program buduje i rozbiera polecenia: włącz, wyłącz, przełącz, jasność, kolor i temperatura barwowa, z szyfrowaniem i bez niego. Testy porównują sumę kontrolną z przykładową ramką z IEEE 802.15.4, szyfr z opublikowanym wektorem testowym (AES-CCM*), a całe zaszyfrowane ramki z drugą implementacją. Adresy i klucze są wymyślone.

Suma kontrolna wykrywa każde uszkodzenie do trzech bitów, policzone dla wszystkich kombinacji. Z 891 881 376 sposobów uszkodzenia czterech bitów przepuszcza 25 248. Takie przypadki, i próby oszustwa, wyłapuje podpis (MIC, 4 bajty): test zmienia po jednym bicie w każdym zaszyfrowanym albo podpisanym bajcie, poprawia sumę kontrolną, a program odrzuca wszystkie takie ramki.

## Cena dwukrotnego kliknięcia

![Błędne odpowiedzi w zależności od czasu oczekiwania przycisku: przy 350 ms oba rodzaje pomyłek są poniżej 2 procent](docs/assets/button.png)

Przycisk nie wie, że kliknięcie już się skończyło. Musi poczekać, czy nie będzie drugiego. Przy 350 ms bierze 1,6 % dwukrotnych kliknięć za dwa osobne, a 1,8 % dwóch osobnych za dwukrotne. Cena jest taka, że pojedyncze kliknięcie przychodzi 460 ms (mediana) po dotknięciu przycisku. Mediana drogi przez radio to tylko 56 ms, z czego 40 ms to założony czas bramy. Szybkość palców też jest założona, nikogo nie mierzono.

## Sceny z zajęć

![Niebieska lampa i trzy ekrany telefonu: kliknięcie włącza kanał 1, dwukrotne kliknięcie włącza wszystko, a potem wyłącza, kliknięcie wyłącza kanał 1 po minucie](docs/assets/screens.jpg)

Sceny z laboratorium są w pliku [data/lab5.yaml](data/lab5.yaml), przepisane z naszych ekranów i ze sprawozdania. `beelab scenes` uruchamia je z zegarem, który nie czeka.

![Oś czasu trzech scen: wyłączenie po 1, 2 i 3 minutach, na zajęciach ponad 30 sekund później](docs/assets/scenes.png)

`beelab scenes` naciska po 0, 2 i 10 s, tak jak trzy próbne naciśnięcia w historii naszego przycisku. Na wykresie każdy pasek zaczyna się od swojego naciśnięcia. Na zajęciach trzy sceny z opóźnieniem uruchamiane przyciskiem wykonywały się ponad 30 s za późno. Dwie uruchamiane w telefonie zadziałały po około minucie, tak jak były ustawione. Od naciśnięcia przycisku do stuknięcia przekaźnika mijało około 3 do 10 s. To szacunki grupy. Skoki radiowe z symulacji tłumaczą mniej niż jedną dziesiątą sekundy. Nie zmierzyliśmy, skąd bierze się reszta: z bramy, z aplikacji w telefonie, z jej serwera czy z Wi-Fi w laboratorium.

## Co poszło nie tak i co zmieniłem

| Co | Jak wyszło | Teraz |
|---|---|---|
| Nasza scena dla dwukrotnego kliknięcia miała dwa polecenia, najpierw włącz wszystko, potem wyłącz wszystko | Na zajęciach oba kanały były na końcu zawsze wyłączone, scena niczego nie przełączała | Test uruchamia ją z czterech stanów początkowych i pokazuje dlaczego |
| Na zajęciach nikt nie używał stopera i nikt nie nagrał radia | Czasy są szacunkami i nie wiadomo, która część była wolna | Symulacja rozdziela palec, radio i bramę. Następnym razem: stoper i odbiornik USB, który nagrywa ramki |
| Pierwsza wersja programu nie sprawdzała bajtu sterującego w nagłówku bezpieczeństwa | Test ze zmienionym bitem w każdym podpisanym bajcie przepuścił sfałszowaną ramkę | Bajt jest sprawdzany, wszystkie takie ramki są odrzucane |
| Budowanie i rozbieranie ramek korzysta z tej samej reguły szyfrowania | Kiedy celowo wstawiono złą wartość jednorazową (nonce), wszystkie testy i tak przechodziły | Dwie całe zaszyfrowane ramki z drugiej implementacji są porównywane bajt po bajcie |
| Pierwszy przycisk wierzył potwierdzeniu sąsiada | Zostawał przy lampie, która nie miała drogi do bramy | Drugi rodzaj przycisku czeka na odpowiedź z bramy, oba są na wykresie |

## Uruchomienie

```bash
git clone https://github.com/hapole0n/zigbee-button-lab
cd zigbee-button-lab
python -m venv .venv && source .venv/bin/activate
pip install -e ".[pictures,dev]"
beelab heal --events                                 # mieszkanie z filmu, każda wiadomość z czasem
beelab heal --lost-after 1 --wall brick              # inny przycisk, inne ściany
beelab heal --no-kitchen                             # bez lampy w kuchni nie ma drogi powrotnej
beelab study --flats 200 --wall concrete             # statystyka z losowych mieszkań
beelab frame colour 11469 5243 5                     # zbuduj ramkę i rozbierz ją
beelab explain 61882F621A073C215B48000000215B1E90000106000401011101050179E4   # rozbierz bajty
beelab button                                        # czas oczekiwania a błędne odpowiedzi
beelab scenes --late 30                              # sceny z zajęć
pytest
```

W Windows środowisko włącza `.venv\Scripts\activate`. `python tools/results.py` zapisuje wszystkie obliczone liczby z tej strony do [results.json](results.json), a `tools/charts.py` i `tools/films.py` rysują obrazy (filmy wymagają ffmpeg i img2webp). Filmy w pełnym rozmiarze są w [wydaniu](https://github.com/hapole0n/zigbee-button-lab/releases/latest).

| Folder | Co zawiera |
|---|---|
| `src/beelab/` | ramki, mieszkanie i radio, sieć, statystyka, przycisk, sceny, polecenia |
| `data/` | sceny z zajęć |
| `tools/` | liczby, wykresy, zdjęcie, śledzenie promieni i filmy |
| `tests/` | 193 testy: opublikowane wartości, całe ramki z drugiej implementacji, przypadki policzone na kartce, uszkodzone i sfałszowane ramki, zgaszone lampy, liczby z tej strony |
| `coursework/` | części naszego sprawozdania i pięć zrzutów ekranu |

## Ograniczenia

- Nie zmierzono żadnej prawdziwej sieci. Założone są: tłumienie ściany (3, 8 i 15 dB), szum (-96 dBm), meble (rozrzut 4 dB), moc nadawania (4 dBm), anteny (-8 dB), spadek sygnału z odległością (wykładnik 2,2), przerwa, która rośnie przy każdym powtórzeniu, cierpliwość urządzeń (1 i 1,6 s), 5 ms na obudzenie przycisku, 40 ms dla bramy, 2 s między naciśnięciami i szybkość palców. Te wartości są w [flat.py](src/beelab/flat.py), [network.py](src/beelab/network.py), [study.py](src/beelab/study.py) i [button.py](src/beelab/button.py), tam można je zmienić.
- Prawdziwe przyciski różnią się między sobą. Nie wiadomo, co przycisk z zajęć robi po zgubionej wiadomości, bo tego nie sprawdziliśmy.
- Drzwi liczą się jak ściany, wszystkie pokoje są na jednym piętrze, a dwa urządzenia nigdy nie mówią jednocześnie. W sieci z dużym ruchem i wieloma sieciami Wi-Fi obok będzie gorzej.
- Bez ścian symulowany sygnał zrównuje się z założonym szumem dopiero na 226 m i 93 % ramek nadal tam dociera. Dla małych urządzeń to wynik optymistyczny, więc prawdziwe połączenia mogą zerwać się wcześniej.
- Mieszkania są losowymi prostokątami, mają od 4 do 13 pokoi i nie opisują prawdziwych domów. Średnio jest w nich 7 pokoi i 5 inteligentnych lamp.
- Program rozumie jeden rodzaj ramki z danymi. Niczego nie nagrywa i nie rozmawia ze sprzętem.

Pomysły na później: nagrać prawdziwe ramki odbiornikiem USB i podać je programowi, zmierzyć prawdziwy przycisk przy zgaszonej lampie, dodać kilka pięter i stronę, na której lampy ustawia się myszą.

## O projekcie

Laboratorium 5 z przedmiotu Systemy zarządzania budynkiem, studia magisterskie na Politechnice Lubelskiej, 14 grudnia 2026. Sceny i sprawozdanie są pracą naszej grupy: Oleh Kropyva, Illia Lipsha, Ihor Paukov i Fedorchuk. Symulacja powstała w grudniu 2026. Zobacz też [iot-home-lab](https://github.com/hapole0n/iot-home-lab) (laboratorium 3) i [radio-433-lab](https://github.com/hapole0n/radio-433-lab) (laboratorium 4).

Pliki w `coursework/` trafiły do gita w grudniu 2026, każdy commit ma datę swojego pliku. Wszystko inne ma datę dnia, w którym powstało. Pominięte są części sprawozdania, w których widać nazwę naszej lampy albo instrukcję.

Kod: [MIT](LICENSE), bez tekstów i obrazów grupy (`coursework/`, `docs/photos/`, `stand.jpg`, `screens.jpg`). Czcionki w `tools/style/fonts`: SIL Open Font License. Zigbee jest znakiem Connectivity Standards Alliance, projekt nie ma z nią związku. Kontakt: mail@kropyva.com
