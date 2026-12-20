# TuxoLogo

Logo-szerű, pingvines (Tuxo) rajzolóprogram Pythonban és pygame-ben.

## Indítás

```sh
cd /home/ati/python3/tuxologo
./tuxologo.sh
```

vagy:

```sh
python3 -m tuxologo
```

## Főbb funkciók

- **Felülnézeti Tuxo pingvin** kurzor, amely a mozgási irányba fordul
- **Osztott képernyő**: bal oldalon szintaxiskiemelt kódszerkesztő (sorszámokkal, magyar ékezetekkel, visszavonással, vágólappal), jobb oldalon 680×680-as rajzvászon opcionális koordinátaráccsal
- **6 mentési slot** (`~/.local/share/tuxologo/slots.json`) + **fájlba mentés / betöltés** (`.tlogo`, `.logo`, `.txt`) + **PNG export**
- **Magyar és angol Logo-parancsok**:
  - Mozgás: `ELŐRE`/`FD`, `HÁTRA`/`BK`, `JOBBRA`/`RT`, `BALRA`/`LT`, `UGRÁS`/`GOTO`, `IRÁNY`/`SETH`, `HAZA`/`HOME`
  - Toll és színek: `TOLLFEL`/`PU`, `TOLLLE`/`PD`, `SZÍN`/`COLOR`, `HÁTTÉR`/`BG`, `VASTAGSÁG`/`WIDTH`, `TÖRÖL`/`CLEAR`, `TISZTÍT`/`CLEAN`
  - Alakzatok és kitöltés: `KÖR`/`CIRCLE`, `KÖRÍV`/`ARC`, `SOKSZÖG`/`POLYGON`, `CSILLAG`/`STAR`, `SUGARAK`/`RAYS`, `PONT`/`DOT`, `KITÖLT`/`FILL`
  - Ciklusok, változók, eljárások: `ISMÉT`/`REPEAT`, `CIKLUS`/`FOR`, `AMÍG`/`WHILE`, `LEGYEN`/`SET`/`=`, `HA`/`IF`/`KÜLÖNBEN`/`ELSE`, `ELJÁRÁS`/`DEF`, `TO ... END`
- **6 beépített példaprogram**, beépített **Súgó (F1)**, **HU/EN** nyelvváltó és **M/S** hangkapcsolók

## Licenc

MIT © 2026 Siposs Attila
