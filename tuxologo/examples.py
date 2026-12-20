"""Built-in example Logo programs showcasing TuxoLogo features."""
from __future__ import annotations

EXAMPLES: list[dict[str, str]] = [
    {
        "id": "house",
        "name_hu": "Házikó és napocska",
        "name_en": "Cozy House & Sun",
        "code": """\
; Házikó kitöltéssel, napocskával és sugarakkal
HÁTTÉR #eaf6ff
VASTAGSÁG 3

; Zöld domb alul
TOLLFEL
UGRÁS -340 -140
TOLLLE
SZÍN zöld
UGRÁS 340 -140
TOLLFEL
UGRÁS 0 -220
KITÖLT világoszöld

; Ház fala (négyzet)
TOLLFEL
UGRÁS -110 -140
IRÁNY 0
TOLLLE
SZÍN barna
SOKSZÖG 4 200
TOLLFEL
UGRÁS -10 -40
KITÖLT #fff1c9

; Tető (háromszög)
UGRÁS -125 60
IRÁNY 90
TOLLLE
SZÍN piros
UGRÁS 105 60
UGRÁS -10 190
UGRÁS -125 60
TOLLFEL
UGRÁS -10 110
KITÖLT korall

; Ajtó
UGRÁS -35 -140
IRÁNY 0
TOLLLE
SZÍN barna
UGRÁS -35 -55
UGRÁS 15 -55
UGRÁS 15 -140
TOLLFEL
UGRÁS -10 -95
KITÖLT narancs

; Ablak
UGRÁS 35 -30
IRÁNY 0
TOLLLE
SZÍN sötétkék
SOKSZÖG 4 42
TOLLFEL
UGRÁS 56 -9
KITÖLT jégkék

; Napocska sugarakkal
UGRÁS 200 210
IRÁNY 0
TOLLLE
SZÍN narancs
VASTAGSÁG 3
SUGARAK 12 64
SZÍN sárga
PONT 34
SZÍN narancs
KÖR 34

; Tuxo visszasétál a kertbe
TOLLFEL
UGRÁS -190 -160
IRÁNY 35
""",
    },
    {
        "id": "spiral",
        "name_hu": "Színes spirál",
        "name_en": "Rainbow Spiral",
        "code": """\
; Színes sokszög-spirál ciklusokkal és változóval
HÁTTÉR #181a2c
VASTAGSÁG 2
LEGYEN hossz 10

CIKLUS i 1 72 [
  SZÍN (i % 16 + 2)
  ELŐRE hossz
  JOBBRA 61
  LEGYEN hossz (hossz + 4.2)
]

TOLLFEL
HAZA
""",
    },
    {
        "id": "flower",
        "name_hu": "Virág körívekből",
        "name_en": "Arc Flower",
        "code": """\
; Virág körívekkel (KÖRÍV) és kitöltéssel
HÁTTÉR #fff7fb
VASTAGSÁG 3

ELJÁRÁS szirom [sugár] [
  KÖRÍV sugár 90
  JOBBRA 90
  KÖRÍV sugár 90
  JOBBRA 90
]

; Szár és levelek
TOLLFEL
UGRÁS 0 -250
IRÁNY 0
TOLLLE
SZÍN zöld
VASTAGSÁG 5
ELŐRE 230
VASTAGSÁG 3
JOBBRA 35
szirom 70
BALRA 125
szirom 70

; Szirmok körben
TOLLFEL
UGRÁS 0 10
IRÁNY 0
TOLLLE
VASTAGSÁG 3
ISMÉT 8 [
  HA (CIKLUS % 2 == 0) [
    SZÍN rózsaszín
  ] KÜLÖNBEN [
    SZÍN lila
  ]
  szirom 115
  JOBBRA 45
]

; Virág közepe
SZÍN narancs
KÖR 34
KITÖLT sárga
""",
    },
    {
        "id": "snowflake",
        "name_hu": "Antarktiszi hópehely",
        "name_en": "Antarctic Snowflake",
        "code": """\
; Jégkristály sugarakkal és eljárással
HÁTTÉR #0e2444
VASTAGSÁG 3

ELJÁRÁS ág [hossz] [
  ELŐRE hossz
  JOBBRA 45
  ELŐRE (hossz * 0.4)
  HÁTRA (hossz * 0.4)
  BALRA 90
  ELŐRE (hossz * 0.4)
  HÁTRA (hossz * 0.4)
  JOBBRA 45
  ELŐRE (hossz * 0.55)
  JOBBRA 45
  ELŐRE (hossz * 0.3)
  HÁTRA (hossz * 0.3)
  BALRA 90
  ELŐRE (hossz * 0.3)
  HÁTRA (hossz * 0.3)
  JOBBRA 45
  HÁTRA (hossz * 1.55)
]

SZÍN jégkék
ISMÉT 6 [
  ág 135
  JOBBRA 60
]

SZÍN fehér
VASTAGSÁG 2
SUGARAK 12 75
KÖR 26
KITÖLT cián
""",
    },
    {
        "id": "stars",
        "name_hu": "Csillagok és sokszögek",
        "name_en": "Stars & Polygons",
        "code": """\
; Csillagok, sokszögek és sugarak
HÁTTÉR #1c1836
VASTAGSÁG 2

; Háttér sugarak
SZÍN sötétkék
SUGARAK 24 270

; Középső sokszög-koszorú
ISMÉT 12 [
  SZÍN cián
  SOKSZÖG 6 95
  JOBBRA 30
]

; Arany csillag középen
TOLLFEL
UGRÁS -90 30
IRÁNY 90
TOLLLE
SZÍN arany
VASTAGSÁG 3
CSILLAG 5 180

; Kisebb csillagok a sarkokban
TOLLFEL
UGRÁS -220 210
IRÁNY 90
TOLLLE
SZÍN sárga
CSILLAG 5 60

TOLLFEL
UGRÁS 160 210
IRÁNY 90
TOLLLE
SZÍN rózsaszín
CSILLAG 5 60

TOLLFEL
HAZA
""",
    },
    {
        "id": "fractal_tree",
        "name_hu": "Rekurzív fa",
        "name_en": "Fractal Tree",
        "code": """\
; Rekurzív fa eljárással és változókkal
HÁTTÉR #f4fbff

ELJÁRÁS fa [hossz szint] [
  HA (szint <= 0) [
    SZÍN zöld
    PONT 4
  ] KÜLÖNBEN [
    HA (szint <= 2) [
      SZÍN világoszöld
    ] KÜLÖNBEN [
      SZÍN barna
    ]
    VASTAGSÁG (szint + 1)
    ELŐRE hossz
    BALRA 26
    fa (hossz * 0.72) (szint - 1)
    JOBBRA 52
    fa (hossz * 0.72) (szint - 1)
    BALRA 26
    TOLLFEL
    HÁTRA hossz
    TOLLLE
  ]
]

TOLLFEL
UGRÁS 0 -240
IRÁNY 0
TOLLLE
fa 115 7
""",
    },
]
