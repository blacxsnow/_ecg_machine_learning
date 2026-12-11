# Challenge 2020 — Deduplication and Canonical Inventory

The original Challenge dataset is unchanged.  Signal identity is exact
raw-int16 SHA-256 of the stored payload; source provenance and original
record IDs are preserved.

## 1. Verification of the previous audit

- Challenge PTB-XL records re-hashed: **21837**
- Audit hashes checked: **21837**
- Hash mismatches: **0**
- Confirmed PTB-XL duplicate extra records: **36**
- Confirmed Challenge-only PTB-XL records: **2** (`HR03832`, `HR11838`)

## 2. Deduplication summary

| Quantity | Count |
|---|---:|
| Original Challenge records | **43101** |
| Exact duplicate groups | **763** |
| Duplicate records removed from modelling | **789** |
| Canonical recordings | **42312** |
| Unresolved annotation conflicts | **357** |
| Excluded: non-finite samples | **8** |
| Excluded: extreme rail | **0** |
| Excluded: unresolved conflict | **357** |
| **Final modelling inventory** | **41947** |

## 3. By source

| Source | Original | Canonical | Duplicate extra | Modelling included |
|---|---:|---:|---:|---:|
| cpsc_2018 | 6877 | 6622 | 255 | 6304 |
| cpsc_2018_extra | 3453 | 3049 | 404 | 3024 |
| georgia | 10344 | 10250 | 94 | 10244 |
| ptb | 516 | 516 | 0 | 516 |
| ptb-xl | 21837 | 21801 | 36 | 21787 |
| st_petersburg_incart | 74 | 74 | 0 | 72 |

## 4. Duplicate groups

- PTB-XL duplicate groups: **34**
- Non-PTB-XL duplicate groups: **729**

### PTB-XL groups

| Canonical | Size | Records | Conflict |
|---|---:|---|---|
| `ptbxl-local:13802_hr` | 2 | `["ptb-xl/g1/HR00462", "ptb-xl/g14/HR13802"]` | agree |
| `ptbxl-local:13800_hr` | 2 | `["ptb-xl/g14/HR13799", "ptb-xl/g14/HR13800"]` | agree |
| `ptbxl-local:07778_hr` | 2 | `["ptb-xl/g8/HR07777", "ptb-xl/g8/HR07778"]` | conflict |
| `ptbxl-local:07784_hr` | 2 | `["ptb-xl/g3/HR02511", "ptb-xl/g8/HR07784"]` | agree |
| `ptbxl-local:01371_hr` | 2 | `["ptb-xl/g2/HR01371", "ptb-xl/g14/HR13796"]` | conflict |
| `ptbxl-local:00144_hr` | 2 | `["ptb-xl/g1/HR00143", "ptb-xl/g1/HR00144"]` | agree |
| `ptbxl-local:00457_hr` | 2 | `["ptb-xl/g1/HR00456", "ptb-xl/g1/HR00457"]` | agree |
| `ptbxl-local:07781_hr` | 2 | `["ptb-xl/g1/HR00139", "ptb-xl/g8/HR07781"]` | agree |
| `ptbxl-local:09824_hr` | 2 | `["ptb-xl/g6/HR05817", "ptb-xl/g10/HR09824"]` | conflict |
| `ptbxl-local:13803_hr` | 2 | `["ptb-xl/g1/HR00142", "ptb-xl/g14/HR13803"]` | conflict |
| `ptbxl-local:15741_hr` | 2 | `["ptb-xl/g12/HR11810", "ptb-xl/g16/HR15741"]` | agree |
| `ptbxl-local:00460_hr` | 2 | `["ptb-xl/g1/HR00459", "ptb-xl/g1/HR00460"]` | agree |
| `ptbxl-local:00463_hr` | 2 | `["ptb-xl/g1/HR00145", "ptb-xl/g1/HR00463"]` | agree |
| `ptbxl-local:07780_hr` | 2 | `["ptb-xl/g8/HR07779", "ptb-xl/g8/HR07780"]` | conflict |
| `ptbxl-local:13798_hr` | 2 | `["ptb-xl/g14/HR13797", "ptb-xl/g14/HR13798"]` | agree |
| `ptbxl-local:11816_hr` | 3 | `["ptb-xl/g12/HR11814", "ptb-xl/g12/HR11815", "ptb-xl/g12/HR11816"]` | conflict |
| `ptbxl-local:01370_hr` | 2 | `["ptb-xl/g1/HR00140", "ptb-xl/g2/HR01370"]` | conflict |
| `ptbxl-local:00146_hr` | 2 | `["ptb-xl/g1/HR00146", "ptb-xl/g12/HR11817"]` | agree |
| `ptbxl-local:03797_hr` | 2 | `["ptb-xl/g1/HR00458", "ptb-xl/g4/HR03797"]` | conflict |
| `ptbxl-local:02509_hr` | 2 | `["ptb-xl/g1/HR00141", "ptb-xl/g3/HR02509"]` | conflict |
| `ptbxl-local:03796_hr` | 2 | `["ptb-xl/g4/HR03795", "ptb-xl/g4/HR03796"]` | conflict |
| `ptbxl-local:09823_hr` | 2 | `["ptb-xl/g1/HR00461", "ptb-xl/g10/HR09823"]` | agree |
| `ptbxl-local:13794_hr` | 2 | `["ptb-xl/g14/HR13793", "ptb-xl/g14/HR13794"]` | agree |
| `ptbxl-local:13792_hr` | 2 | `["ptb-xl/g14/HR13791", "ptb-xl/g14/HR13792"]` | agree |
| `ptbxl-local:07783_hr` | 2 | `["ptb-xl/g8/HR07782", "ptb-xl/g8/HR07783"]` | conflict |
| `ptbxl-local:11813_hr` | 2 | `["ptb-xl/g10/HR09825", "ptb-xl/g12/HR11813"]` | agree |
| `ptbxl-local:03799_hr` | 2 | `["ptb-xl/g4/HR03798", "ptb-xl/g4/HR03799"]` | conflict |
| `ptbxl-local:11809_hr` | 2 | `["ptb-xl/g12/HR11809", "ptb-xl/g16/HR15742"]` | agree |
| `ptbxl-local:00138_hr` | 2 | `["ptb-xl/g1/HR00137", "ptb-xl/g1/HR00138"]` | agree |
| `ptbxl-local:18151_hr` | 2 | `["ptb-xl/g19/HR18150", "ptb-xl/g19/HR18151"]` | agree |
| `ptbxl-local:09822_hr` | 2 | `["ptb-xl/g10/HR09821", "ptb-xl/g10/HR09822"]` | conflict |
| `ptbxl-local:03802_hr` | 3 | `["ptb-xl/g4/HR03800", "ptb-xl/g4/HR03801", "ptb-xl/g4/HR03802"]` | conflict |
| `ptbxl-local:09889_hr` | 2 | `["ptb-xl/g10/HR09888", "ptb-xl/g10/HR09889"]` | agree |
| `ptbxl-local:02507_hr` | 2 | `["ptb-xl/g3/HR02506", "ptb-xl/g3/HR02507"]` | agree |

### Non-PTB-XL groups

| Canonical | Size | Records | Conflict |
|---|---:|---|---|
| `challenge:cpsc_2018_extra/g2/Q1582` | 2 | `["cpsc_2018_extra/g2/Q1582", "cpsc_2018_extra/g3/Q2307"]` | agree |
| `challenge:cpsc_2018/g2/A1296` | 2 | `["cpsc_2018/g2/A1296", "cpsc_2018_extra/g2/Q1626"]` | agree |
| `challenge:cpsc_2018/g1/A0502` | 2 | `["cpsc_2018/g1/A0502", "cpsc_2018/g6/A5113"]` | agree |
| `challenge:cpsc_2018/g2/A1417` | 2 | `["cpsc_2018/g2/A1417", "cpsc_2018_extra/g3/Q2719"]` | conflict |
| `challenge:cpsc_2018/g4/A3437` | 2 | `["cpsc_2018/g4/A3437", "cpsc_2018_extra/g3/Q2175"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0898` | 2 | `["cpsc_2018_extra/g1/Q0898", "cpsc_2018_extra/g2/Q1845"]` | agree |
| `challenge:cpsc_2018/g6/A5641` | 2 | `["cpsc_2018/g6/A5641", "cpsc_2018_extra/g3/Q2554"]` | conflict |
| `challenge:cpsc_2018/g2/A1562` | 2 | `["cpsc_2018/g2/A1562", "cpsc_2018/g6/A5807"]` | agree |
| `challenge:cpsc_2018/g2/A1029` | 2 | `["cpsc_2018/g2/A1029", "cpsc_2018/g7/A6149"]` | agree |
| `challenge:cpsc_2018/g7/A6201` | 2 | `["cpsc_2018/g7/A6201", "cpsc_2018/g7/A6525"]` | agree |
| `challenge:cpsc_2018/g2/A1950` | 2 | `["cpsc_2018/g2/A1950", "cpsc_2018/g3/A2282"]` | agree |
| `challenge:georgia/g10/E09035` | 2 | `["georgia/g10/E09035", "georgia/g10/E09036"]` | agree |
| `challenge:cpsc_2018/g2/A1317` | 2 | `["cpsc_2018/g2/A1317", "cpsc_2018/g4/A3126"]` | agree |
| `challenge:cpsc_2018/g4/A3407` | 2 | `["cpsc_2018/g4/A3407", "cpsc_2018/g5/A4392"]` | agree |
| `challenge:cpsc_2018/g3/A2198` | 2 | `["cpsc_2018/g3/A2198", "cpsc_2018_extra/g1/Q0577"]` | conflict |
| `challenge:cpsc_2018/g1/A0010` | 2 | `["cpsc_2018/g1/A0010", "cpsc_2018_extra/g4/Q3553"]` | conflict |
| `challenge:cpsc_2018/g4/A3075` | 2 | `["cpsc_2018/g4/A3075", "cpsc_2018_extra/g2/Q1351"]` | conflict |
| `challenge:cpsc_2018/g7/A6345` | 2 | `["cpsc_2018/g7/A6345", "cpsc_2018_extra/g3/Q3096"]` | conflict |
| `challenge:cpsc_2018/g4/A3734` | 2 | `["cpsc_2018/g4/A3734", "cpsc_2018_extra/g3/Q2880"]` | conflict |
| `challenge:cpsc_2018/g1/A0700` | 2 | `["cpsc_2018/g1/A0700", "cpsc_2018_extra/g3/Q2138"]` | conflict |
| `challenge:cpsc_2018/g4/A3701` | 2 | `["cpsc_2018/g4/A3701", "cpsc_2018_extra/g3/Q2899"]` | conflict |
| `challenge:cpsc_2018/g5/A4408` | 2 | `["cpsc_2018/g5/A4408", "cpsc_2018/g6/A5392"]` | agree |
| `challenge:cpsc_2018/g4/A3074` | 2 | `["cpsc_2018/g4/A3074", "cpsc_2018_extra/g3/Q2278"]` | conflict |
| `challenge:cpsc_2018/g4/A3910` | 2 | `["cpsc_2018/g4/A3910", "cpsc_2018_extra/g3/Q2529"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0693` | 2 | `["cpsc_2018_extra/g1/Q0693", "cpsc_2018_extra/g3/Q2741"]` | agree |
| `challenge:georgia/g1/E00492` | 2 | `["georgia/g1/E00492", "georgia/g1/E00509"]` | agree |
| `challenge:cpsc_2018/g7/A6554` | 2 | `["cpsc_2018/g7/A6554", "cpsc_2018_extra/g2/Q1901"]` | conflict |
| `challenge:cpsc_2018/g2/A1944` | 2 | `["cpsc_2018/g2/A1944", "cpsc_2018_extra/g3/Q3088"]` | conflict |
| `challenge:cpsc_2018/g1/A0675` | 2 | `["cpsc_2018/g1/A0675", "cpsc_2018/g6/A5762"]` | agree |
| `challenge:cpsc_2018/g3/A2367` | 2 | `["cpsc_2018/g3/A2367", "cpsc_2018_extra/g1/Q0787"]` | conflict |
| `challenge:cpsc_2018/g4/A3472` | 2 | `["cpsc_2018/g4/A3472", "cpsc_2018/g7/A6036"]` | agree |
| `challenge:cpsc_2018/g1/A0245` | 2 | `["cpsc_2018/g1/A0245", "cpsc_2018_extra/g4/Q3145"]` | conflict |
| `challenge:georgia/g1/E00493` | 2 | `["georgia/g1/E00493", "georgia/g1/E00510"]` | agree |
| `challenge:cpsc_2018/g3/A2438` | 2 | `["cpsc_2018/g3/A2438", "cpsc_2018/g4/A3371"]` | agree |
| `challenge:cpsc_2018/g6/A5611` | 2 | `["cpsc_2018/g6/A5611", "cpsc_2018_extra/g4/Q3512"]` | conflict |
| `challenge:cpsc_2018/g4/A3040` | 2 | `["cpsc_2018/g4/A3040", "cpsc_2018/g7/A6760"]` | agree |
| `challenge:cpsc_2018/g3/A2310` | 2 | `["cpsc_2018/g3/A2310", "cpsc_2018/g5/A4306"]` | agree |
| `challenge:cpsc_2018/g3/A2514` | 2 | `["cpsc_2018/g3/A2514", "cpsc_2018/g7/A6632"]` | agree |
| `challenge:cpsc_2018/g5/A4718` | 2 | `["cpsc_2018/g5/A4718", "cpsc_2018_extra/g1/Q0579"]` | conflict |
| `challenge:cpsc_2018/g2/A1048` | 2 | `["cpsc_2018/g2/A1048", "cpsc_2018_extra/g2/Q1082"]` | conflict |
| `challenge:cpsc_2018/g2/A1326` | 2 | `["cpsc_2018/g2/A1326", "cpsc_2018/g4/A3741"]` | agree |
| `challenge:cpsc_2018/g1/A0147` | 2 | `["cpsc_2018/g1/A0147", "cpsc_2018_extra/g2/Q1821"]` | conflict |
| `challenge:cpsc_2018/g4/A3183` | 2 | `["cpsc_2018/g4/A3183", "cpsc_2018_extra/g1/Q0549"]` | conflict |
| `challenge:cpsc_2018/g2/A1278` | 2 | `["cpsc_2018/g2/A1278", "cpsc_2018/g4/A3231"]` | agree |
| `challenge:cpsc_2018/g5/A4348` | 2 | `["cpsc_2018/g5/A4348", "cpsc_2018_extra/g2/Q1250"]` | conflict |
| `challenge:cpsc_2018/g3/A2315` | 2 | `["cpsc_2018/g3/A2315", "cpsc_2018_extra/g1/Q0049"]` | conflict |
| `challenge:cpsc_2018/g2/A1098` | 2 | `["cpsc_2018/g2/A1098", "cpsc_2018_extra/g1/Q0437"]` | conflict |
| `challenge:cpsc_2018_extra/g3/Q2717` | 2 | `["cpsc_2018_extra/g3/Q2717", "cpsc_2018_extra/g3/Q2811"]` | conflict |
| `challenge:cpsc_2018/g2/A1086` | 2 | `["cpsc_2018/g2/A1086", "cpsc_2018_extra/g2/Q1530"]` | conflict |
| `challenge:cpsc_2018/g5/A4018` | 2 | `["cpsc_2018/g5/A4018", "cpsc_2018_extra/g3/Q2434"]` | conflict |
| `challenge:cpsc_2018/g5/A4992` | 2 | `["cpsc_2018/g5/A4992", "cpsc_2018/g7/A6250"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0025` | 2 | `["cpsc_2018_extra/g1/Q0025", "cpsc_2018_extra/g3/Q2362"]` | agree |
| `challenge:cpsc_2018/g1/A0435` | 2 | `["cpsc_2018/g1/A0435", "cpsc_2018/g4/A3676"]` | agree |
| `challenge:cpsc_2018/g3/A2221` | 2 | `["cpsc_2018/g3/A2221", "cpsc_2018/g6/A5037"]` | agree |
| `challenge:cpsc_2018/g2/A1854` | 2 | `["cpsc_2018/g2/A1854", "cpsc_2018_extra/g1/Q0145"]` | conflict |
| `challenge:cpsc_2018/g1/A0374` | 2 | `["cpsc_2018/g1/A0374", "cpsc_2018/g2/A1780"]` | agree |
| `challenge:cpsc_2018/g6/A5939` | 2 | `["cpsc_2018/g6/A5939", "cpsc_2018/g7/A6474"]` | agree |
| `challenge:cpsc_2018/g7/A6469` | 2 | `["cpsc_2018/g7/A6469", "cpsc_2018/g7/A6862"]` | agree |
| `challenge:cpsc_2018/g1/A0201` | 2 | `["cpsc_2018/g1/A0201", "cpsc_2018_extra/g3/Q2565"]` | agree |
| `challenge:cpsc_2018/g4/A3551` | 2 | `["cpsc_2018/g4/A3551", "cpsc_2018_extra/g3/Q2957"]` | conflict |
| `challenge:cpsc_2018/g6/A5309` | 2 | `["cpsc_2018/g6/A5309", "cpsc_2018/g7/A6113"]` | agree |
| `challenge:cpsc_2018/g6/A5462` | 2 | `["cpsc_2018/g6/A5462", "cpsc_2018_extra/g2/Q1637"]` | conflict |
| `challenge:cpsc_2018/g1/A0322` | 2 | `["cpsc_2018/g1/A0322", "cpsc_2018/g2/A1047"]` | agree |
| `challenge:cpsc_2018/g2/A1123` | 2 | `["cpsc_2018/g2/A1123", "cpsc_2018_extra/g2/Q1354"]` | conflict |
| `challenge:cpsc_2018/g1/A0922` | 2 | `["cpsc_2018/g1/A0922", "cpsc_2018_extra/g1/Q0978"]` | conflict |
| `challenge:cpsc_2018/g4/A3524` | 2 | `["cpsc_2018/g4/A3524", "cpsc_2018_extra/g3/Q2772"]` | conflict |
| `challenge:cpsc_2018/g1/A0256` | 2 | `["cpsc_2018/g1/A0256", "cpsc_2018_extra/g2/Q1479"]` | agree |
| `challenge:cpsc_2018/g1/A0109` | 2 | `["cpsc_2018/g1/A0109", "cpsc_2018/g2/A1410"]` | agree |
| `challenge:cpsc_2018/g2/A1532` | 2 | `["cpsc_2018/g2/A1532", "cpsc_2018/g2/A1732"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0097` | 2 | `["cpsc_2018_extra/g1/Q0097", "cpsc_2018_extra/g1/Q0129"]` | agree |
| `challenge:cpsc_2018/g5/A4079` | 2 | `["cpsc_2018/g5/A4079", "cpsc_2018_extra/g4/Q3108"]` | conflict |
| `challenge:cpsc_2018/g3/A2111` | 2 | `["cpsc_2018/g3/A2111", "cpsc_2018_extra/g3/Q2332"]` | conflict |
| `challenge:georgia/g1/E00291` | 2 | `["georgia/g1/E00291", "georgia/g1/E00370"]` | agree |
| `challenge:georgia/g1/E00282` | 2 | `["georgia/g1/E00282", "georgia/g1/E00361"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q2005` | 2 | `["cpsc_2018_extra/g2/Q2005", "cpsc_2018_extra/g3/Q2809"]` | agree |
| `challenge:cpsc_2018/g1/A0227` | 2 | `["cpsc_2018/g1/A0227", "cpsc_2018_extra/g2/Q1332"]` | conflict |
| `challenge:cpsc_2018/g1/A0862` | 2 | `["cpsc_2018/g1/A0862", "cpsc_2018/g5/A4713"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0986` | 2 | `["cpsc_2018_extra/g1/Q0986", "cpsc_2018_extra/g2/Q1715"]` | agree |
| `challenge:cpsc_2018/g3/A2756` | 2 | `["cpsc_2018/g3/A2756", "cpsc_2018_extra/g2/Q1517"]` | conflict |
| `challenge:cpsc_2018/g1/A0034` | 2 | `["cpsc_2018/g1/A0034", "cpsc_2018_extra/g3/Q2907"]` | conflict |
| `challenge:cpsc_2018/g3/A2436` | 2 | `["cpsc_2018/g3/A2436", "cpsc_2018/g5/A4615"]` | agree |
| `challenge:cpsc_2018/g3/A2237` | 2 | `["cpsc_2018/g3/A2237", "cpsc_2018_extra/g2/Q1948"]` | conflict |
| `challenge:cpsc_2018/g4/A3562` | 2 | `["cpsc_2018/g4/A3562", "cpsc_2018_extra/g1/Q0414"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0270` | 2 | `["cpsc_2018_extra/g1/Q0270", "cpsc_2018_extra/g3/Q2266"]` | conflict |
| `challenge:georgia/g10/E09988` | 2 | `["georgia/g10/E09988", "georgia/g11/E10002"]` | agree |
| `challenge:cpsc_2018_extra/g3/Q2408` | 2 | `["cpsc_2018_extra/g3/Q2408", "cpsc_2018_extra/g4/Q3534"]` | agree |
| `challenge:cpsc_2018/g2/A1306` | 2 | `["cpsc_2018/g2/A1306", "cpsc_2018/g3/A2357"]` | agree |
| `challenge:cpsc_2018/g4/A3420` | 2 | `["cpsc_2018/g4/A3420", "cpsc_2018_extra/g3/Q3030"]` | conflict |
| `challenge:georgia/g1/E00253` | 2 | `["georgia/g1/E00253", "georgia/g1/E00329"]` | agree |
| `challenge:cpsc_2018/g4/A3628` | 2 | `["cpsc_2018/g4/A3628", "cpsc_2018_extra/g2/Q1113"]` | conflict |
| `challenge:cpsc_2018/g1/A0848` | 2 | `["cpsc_2018/g1/A0848", "cpsc_2018/g5/A4756"]` | agree |
| `challenge:cpsc_2018/g2/A1564` | 2 | `["cpsc_2018/g2/A1564", "cpsc_2018_extra/g3/Q2120"]` | conflict |
| `challenge:georgia/g1/E00057` | 2 | `["georgia/g1/E00057", "georgia/g1/E00060"]` | agree |
| `challenge:georgia/g1/E00237` | 2 | `["georgia/g1/E00237", "georgia/g1/E00310"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0343` | 2 | `["cpsc_2018_extra/g1/Q0343", "cpsc_2018_extra/g3/Q2979"]` | agree |
| `challenge:georgia/g1/E00489` | 2 | `["georgia/g1/E00489", "georgia/g1/E00507"]` | agree |
| `challenge:cpsc_2018/g5/A4610` | 2 | `["cpsc_2018/g5/A4610", "cpsc_2018_extra/g3/Q3076"]` | conflict |
| `challenge:cpsc_2018_extra/g3/Q2147` | 2 | `["cpsc_2018_extra/g3/Q2147", "cpsc_2018_extra/g3/Q3105"]` | conflict |
| `challenge:cpsc_2018/g7/A6338` | 2 | `["cpsc_2018/g7/A6338", "cpsc_2018_extra/g2/Q2033"]` | conflict |
| `challenge:cpsc_2018/g2/A1344` | 2 | `["cpsc_2018/g2/A1344", "cpsc_2018/g3/A2297"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1588` | 2 | `["cpsc_2018_extra/g2/Q1588", "cpsc_2018_extra/g3/Q2900"]` | agree |
| `challenge:georgia/g8/E07509` | 2 | `["georgia/g8/E07509", "georgia/g8/E07510"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1768` | 2 | `["cpsc_2018_extra/g2/Q1768", "cpsc_2018_extra/g4/Q3577"]` | agree |
| `challenge:cpsc_2018/g2/A1841` | 2 | `["cpsc_2018/g2/A1841", "cpsc_2018/g7/A6790"]` | agree |
| `challenge:cpsc_2018/g7/A6424` | 2 | `["cpsc_2018/g7/A6424", "cpsc_2018_extra/g3/Q2132"]` | conflict |
| `challenge:cpsc_2018/g2/A1193` | 2 | `["cpsc_2018/g2/A1193", "cpsc_2018/g7/A6592"]` | agree |
| `challenge:cpsc_2018/g3/A2844` | 2 | `["cpsc_2018/g3/A2844", "cpsc_2018_extra/g2/Q1903"]` | conflict |
| `challenge:cpsc_2018/g4/A3837` | 3 | `["cpsc_2018/g4/A3837", "cpsc_2018/g5/A4990", "cpsc_2018/g7/A6807"]` | agree |
| `challenge:cpsc_2018/g1/A0804` | 2 | `["cpsc_2018/g1/A0804", "cpsc_2018/g2/A1108"]` | agree |
| `challenge:cpsc_2018/g1/A0575` | 2 | `["cpsc_2018/g1/A0575", "cpsc_2018/g2/A1452"]` | agree |
| `challenge:cpsc_2018/g5/A4210` | 2 | `["cpsc_2018/g5/A4210", "cpsc_2018_extra/g3/Q2221"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0359` | 2 | `["cpsc_2018_extra/g1/Q0359", "cpsc_2018_extra/g3/Q2785"]` | agree |
| `challenge:cpsc_2018/g2/A1340` | 2 | `["cpsc_2018/g2/A1340", "cpsc_2018/g3/A2732"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0676` | 2 | `["cpsc_2018_extra/g1/Q0676", "cpsc_2018_extra/g2/Q1084"]` | agree |
| `challenge:cpsc_2018/g3/A2558` | 2 | `["cpsc_2018/g3/A2558", "cpsc_2018_extra/g1/Q0128"]` | conflict |
| `challenge:cpsc_2018/g4/A3009` | 2 | `["cpsc_2018/g4/A3009", "cpsc_2018/g6/A5142"]` | agree |
| `challenge:cpsc_2018/g6/A5774` | 2 | `["cpsc_2018/g6/A5774", "cpsc_2018_extra/g1/Q0441"]` | conflict |
| `challenge:cpsc_2018/g5/A4062` | 2 | `["cpsc_2018/g5/A4062", "cpsc_2018_extra/g3/Q2390"]` | conflict |
| `challenge:cpsc_2018/g3/A2729` | 2 | `["cpsc_2018/g3/A2729", "cpsc_2018_extra/g2/Q1791"]` | conflict |
| `challenge:georgia/g1/E00504` | 2 | `["georgia/g1/E00504", "georgia/g1/E00524"]` | agree |
| `challenge:georgia/g11/E10012` | 2 | `["georgia/g11/E10012", "georgia/g11/E10030"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0839` | 2 | `["cpsc_2018_extra/g1/Q0839", "cpsc_2018_extra/g4/Q3203"]` | conflict |
| `challenge:cpsc_2018/g5/A4815` | 2 | `["cpsc_2018/g5/A4815", "cpsc_2018/g6/A5127"]` | agree |
| `challenge:cpsc_2018/g5/A4181` | 2 | `["cpsc_2018/g5/A4181", "cpsc_2018/g7/A6316"]` | agree |
| `challenge:cpsc_2018/g1/A0152` | 2 | `["cpsc_2018/g1/A0152", "cpsc_2018/g6/A5597"]` | agree |
| `challenge:georgia/g9/E08566` | 2 | `["georgia/g9/E08566", "georgia/g9/E08568"]` | agree |
| `challenge:cpsc_2018/g1/A0953` | 2 | `["cpsc_2018/g1/A0953", "cpsc_2018/g4/A3823"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0051` | 2 | `["cpsc_2018_extra/g1/Q0051", "cpsc_2018_extra/g1/Q0063"]` | conflict |
| `challenge:cpsc_2018/g4/A3640` | 2 | `["cpsc_2018/g4/A3640", "cpsc_2018/g7/A6394"]` | agree |
| `challenge:cpsc_2018/g4/A3063` | 2 | `["cpsc_2018/g4/A3063", "cpsc_2018/g4/A3491"]` | agree |
| `challenge:georgia/g11/E10014` | 2 | `["georgia/g11/E10014", "georgia/g11/E10034"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0162` | 2 | `["cpsc_2018_extra/g1/Q0162", "cpsc_2018_extra/g2/Q2009"]` | agree |
| `challenge:cpsc_2018/g3/A2296` | 2 | `["cpsc_2018/g3/A2296", "cpsc_2018/g6/A5972"]` | agree |
| `challenge:cpsc_2018/g6/A5181` | 2 | `["cpsc_2018/g6/A5181", "cpsc_2018/g6/A5578"]` | agree |
| `challenge:cpsc_2018/g2/A1656` | 2 | `["cpsc_2018/g2/A1656", "cpsc_2018/g6/A5770"]` | agree |
| `challenge:cpsc_2018/g2/A1539` | 2 | `["cpsc_2018/g2/A1539", "cpsc_2018/g5/A4873"]` | agree |
| `challenge:cpsc_2018/g1/A0649` | 2 | `["cpsc_2018/g1/A0649", "cpsc_2018/g5/A4080"]` | agree |
| `challenge:georgia/g10/E09938` | 2 | `["georgia/g10/E09938", "georgia/g11/E10338"]` | agree |
| `challenge:cpsc_2018/g1/A0601` | 2 | `["cpsc_2018/g1/A0601", "cpsc_2018_extra/g1/Q0571"]` | conflict |
| `challenge:cpsc_2018/g4/A3346` | 2 | `["cpsc_2018/g4/A3346", "cpsc_2018_extra/g2/Q1336"]` | conflict |
| `challenge:cpsc_2018/g6/A5971` | 2 | `["cpsc_2018/g6/A5971", "cpsc_2018/g7/A6048"]` | agree |
| `challenge:cpsc_2018/g6/A5295` | 2 | `["cpsc_2018/g6/A5295", "cpsc_2018_extra/g2/Q1452"]` | conflict |
| `challenge:cpsc_2018/g4/A3536` | 2 | `["cpsc_2018/g4/A3536", "cpsc_2018/g6/A5042"]` | agree |
| `challenge:cpsc_2018/g7/A6213` | 2 | `["cpsc_2018/g7/A6213", "cpsc_2018_extra/g2/Q1089"]` | conflict |
| `challenge:cpsc_2018/g1/A0670` | 2 | `["cpsc_2018/g1/A0670", "cpsc_2018/g5/A4614"]` | agree |
| `challenge:cpsc_2018/g4/A3107` | 2 | `["cpsc_2018/g4/A3107", "cpsc_2018/g6/A5952"]` | agree |
| `challenge:georgia/g1/E00939` | 2 | `["georgia/g1/E00939", "georgia/g1/E00950"]` | agree |
| `challenge:cpsc_2018/g4/A3089` | 2 | `["cpsc_2018/g4/A3089", "cpsc_2018/g5/A4199"]` | agree |
| `challenge:cpsc_2018/g5/A4595` | 2 | `["cpsc_2018/g5/A4595", "cpsc_2018_extra/g3/Q2337"]` | conflict |
| `challenge:cpsc_2018/g2/A1342` | 2 | `["cpsc_2018/g2/A1342", "cpsc_2018_extra/g1/Q0633"]` | conflict |
| `challenge:cpsc_2018/g4/A3768` | 2 | `["cpsc_2018/g4/A3768", "cpsc_2018_extra/g2/Q1313"]` | conflict |
| `challenge:cpsc_2018/g5/A4410` | 2 | `["cpsc_2018/g5/A4410", "cpsc_2018_extra/g1/Q0435"]` | conflict |
| `challenge:cpsc_2018/g1/A0883` | 2 | `["cpsc_2018/g1/A0883", "cpsc_2018/g2/A1624"]` | agree |
| `challenge:cpsc_2018/g1/A0796` | 2 | `["cpsc_2018/g1/A0796", "cpsc_2018/g7/A6629"]` | agree |
| `challenge:cpsc_2018/g3/A2216` | 2 | `["cpsc_2018/g3/A2216", "cpsc_2018_extra/g2/Q1248"]` | conflict |
| `challenge:cpsc_2018_extra/g4/Q3318` | 2 | `["cpsc_2018_extra/g4/Q3318", "cpsc_2018_extra/g4/Q3420"]` | agree |
| `challenge:cpsc_2018/g2/A1503` | 2 | `["cpsc_2018/g2/A1503", "cpsc_2018_extra/g3/Q2761"]` | conflict |
| `challenge:cpsc_2018/g1/A0478` | 2 | `["cpsc_2018/g1/A0478", "cpsc_2018/g6/A5211"]` | agree |
| `challenge:georgia/g7/E06898` | 2 | `["georgia/g7/E06898", "georgia/g7/E06913"]` | agree |
| `challenge:cpsc_2018/g2/A1796` | 2 | `["cpsc_2018/g2/A1796", "cpsc_2018_extra/g2/Q1614"]` | conflict |
| `challenge:georgia/g11/E10018` | 2 | `["georgia/g11/E10018", "georgia/g11/E10035"]` | agree |
| `challenge:georgia/g1/E00297` | 2 | `["georgia/g1/E00297", "georgia/g1/E00376"]` | agree |
| `challenge:cpsc_2018/g6/A5071` | 2 | `["cpsc_2018/g6/A5071", "cpsc_2018_extra/g2/Q1310"]` | conflict |
| `challenge:cpsc_2018/g5/A4536` | 2 | `["cpsc_2018/g5/A4536", "cpsc_2018/g6/A5581"]` | agree |
| `challenge:cpsc_2018/g2/A1793` | 2 | `["cpsc_2018/g2/A1793", "cpsc_2018_extra/g2/Q1505"]` | conflict |
| `challenge:cpsc_2018/g3/A2903` | 2 | `["cpsc_2018/g3/A2903", "cpsc_2018_extra/g2/Q1552"]` | conflict |
| `challenge:cpsc_2018/g6/A5254` | 2 | `["cpsc_2018/g6/A5254", "cpsc_2018_extra/g3/Q2392"]` | conflict |
| `challenge:cpsc_2018/g4/A3140` | 2 | `["cpsc_2018/g4/A3140", "cpsc_2018/g6/A5967"]` | agree |
| `challenge:cpsc_2018/g6/A5782` | 2 | `["cpsc_2018/g6/A5782", "cpsc_2018/g7/A6174"]` | agree |
| `challenge:cpsc_2018/g5/A4616` | 2 | `["cpsc_2018/g5/A4616", "cpsc_2018/g6/A5010"]` | agree |
| `challenge:cpsc_2018/g2/A1779` | 2 | `["cpsc_2018/g2/A1779", "cpsc_2018_extra/g2/Q1177"]` | conflict |
| `challenge:cpsc_2018/g4/A3119` | 2 | `["cpsc_2018/g4/A3119", "cpsc_2018/g7/A6067"]` | agree |
| `challenge:cpsc_2018/g2/A1233` | 2 | `["cpsc_2018/g2/A1233", "cpsc_2018/g4/A3205"]` | agree |
| `challenge:cpsc_2018/g1/A0421` | 2 | `["cpsc_2018/g1/A0421", "cpsc_2018_extra/g2/Q1774"]` | conflict |
| `challenge:cpsc_2018/g6/A5775` | 2 | `["cpsc_2018/g6/A5775", "cpsc_2018/g7/A6180"]` | agree |
| `challenge:georgia/g10/E09378` | 2 | `["georgia/g10/E09378", "georgia/g10/E09386"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0379` | 2 | `["cpsc_2018_extra/g1/Q0379", "cpsc_2018_extra/g4/Q3308"]` | agree |
| `challenge:cpsc_2018/g5/A4194` | 2 | `["cpsc_2018/g5/A4194", "cpsc_2018_extra/g3/Q2319"]` | conflict |
| `challenge:cpsc_2018/g2/A1118` | 2 | `["cpsc_2018/g2/A1118", "cpsc_2018/g5/A4430"]` | agree |
| `challenge:cpsc_2018/g3/A2536` | 2 | `["cpsc_2018/g3/A2536", "cpsc_2018_extra/g2/Q1418"]` | conflict |
| `challenge:cpsc_2018/g6/A5054` | 2 | `["cpsc_2018/g6/A5054", "cpsc_2018_extra/g1/Q0178"]` | conflict |
| `challenge:cpsc_2018/g2/A1107` | 2 | `["cpsc_2018/g2/A1107", "cpsc_2018_extra/g2/Q1144"]` | conflict |
| `challenge:cpsc_2018/g2/A1262` | 2 | `["cpsc_2018/g2/A1262", "cpsc_2018/g2/A1689"]` | agree |
| `challenge:cpsc_2018/g6/A5961` | 2 | `["cpsc_2018/g6/A5961", "cpsc_2018_extra/g1/Q0136"]` | conflict |
| `challenge:cpsc_2018/g6/A5946` | 2 | `["cpsc_2018/g6/A5946", "cpsc_2018_extra/g3/Q2253"]` | conflict |
| `challenge:cpsc_2018/g3/A2794` | 2 | `["cpsc_2018/g3/A2794", "cpsc_2018/g7/A6075"]` | agree |
| `challenge:cpsc_2018/g6/A5408` | 3 | `["cpsc_2018/g6/A5408", "cpsc_2018/g7/A6409", "cpsc_2018_extra/g1/Q0653"]` | conflict |
| `challenge:georgia/g9/E08765` | 2 | `["georgia/g9/E08765", "georgia/g9/E08845"]` | agree |
| `challenge:cpsc_2018/g3/A2156` | 3 | `["cpsc_2018/g3/A2156", "cpsc_2018_extra/g2/Q1266", "cpsc_2018_extra/g2/Q1438"]` | conflict |
| `challenge:cpsc_2018/g7/A6581` | 2 | `["cpsc_2018/g7/A6581", "cpsc_2018_extra/g3/Q2516"]` | conflict |
| `challenge:cpsc_2018/g1/A0840` | 2 | `["cpsc_2018/g1/A0840", "cpsc_2018_extra/g1/Q0722"]` | conflict |
| `challenge:cpsc_2018/g6/A5957` | 2 | `["cpsc_2018/g6/A5957", "cpsc_2018_extra/g1/Q0405"]` | conflict |
| `challenge:cpsc_2018/g7/A6210` | 2 | `["cpsc_2018/g7/A6210", "cpsc_2018_extra/g1/Q0103"]` | conflict |
| `challenge:georgia/g10/E09944` | 2 | `["georgia/g10/E09944", "georgia/g11/E10334"]` | agree |
| `challenge:cpsc_2018/g6/A5945` | 2 | `["cpsc_2018/g6/A5945", "cpsc_2018_extra/g1/Q0649"]` | agree |
| `challenge:cpsc_2018/g2/A1409` | 2 | `["cpsc_2018/g2/A1409", "cpsc_2018_extra/g3/Q2780"]` | conflict |
| `challenge:cpsc_2018/g3/A2789` | 2 | `["cpsc_2018/g3/A2789", "cpsc_2018/g4/A3360"]` | agree |
| `challenge:cpsc_2018/g1/A0185` | 2 | `["cpsc_2018/g1/A0185", "cpsc_2018_extra/g3/Q2504"]` | agree |
| `challenge:cpsc_2018/g1/A0112` | 2 | `["cpsc_2018/g1/A0112", "cpsc_2018/g3/A2791"]` | agree |
| `challenge:cpsc_2018/g1/A0979` | 2 | `["cpsc_2018/g1/A0979", "cpsc_2018/g3/A2161"]` | agree |
| `challenge:cpsc_2018/g1/A0101` | 2 | `["cpsc_2018/g1/A0101", "cpsc_2018_extra/g1/Q0048"]` | conflict |
| `challenge:cpsc_2018/g4/A3222` | 2 | `["cpsc_2018/g4/A3222", "cpsc_2018_extra/g2/Q1942"]` | conflict |
| `challenge:cpsc_2018/g6/A5067` | 2 | `["cpsc_2018/g6/A5067", "cpsc_2018_extra/g3/Q2588"]` | conflict |
| `challenge:cpsc_2018/g3/A2551` | 2 | `["cpsc_2018/g3/A2551", "cpsc_2018_extra/g2/Q1349"]` | conflict |
| `challenge:cpsc_2018/g5/A4715` | 2 | `["cpsc_2018/g5/A4715", "cpsc_2018_extra/g1/Q1020"]` | conflict |
| `challenge:cpsc_2018/g2/A1802` | 2 | `["cpsc_2018/g2/A1802", "cpsc_2018_extra/g3/Q2910"]` | conflict |
| `challenge:cpsc_2018/g5/A4464` | 2 | `["cpsc_2018/g5/A4464", "cpsc_2018_extra/g2/Q1075"]` | agree |
| `challenge:cpsc_2018/g5/A4904` | 2 | `["cpsc_2018/g5/A4904", "cpsc_2018_extra/g2/Q1974"]` | conflict |
| `challenge:cpsc_2018/g4/A3746` | 2 | `["cpsc_2018/g4/A3746", "cpsc_2018_extra/g1/Q0050"]` | conflict |
| `challenge:georgia/g1/E00262` | 2 | `["georgia/g1/E00262", "georgia/g1/E00343"]` | agree |
| `challenge:cpsc_2018/g2/A1544` | 2 | `["cpsc_2018/g2/A1544", "cpsc_2018/g3/A2173"]` | agree |
| `challenge:georgia/g9/E08727` | 2 | `["georgia/g9/E08727", "georgia/g9/E08813"]` | agree |
| `challenge:cpsc_2018/g1/A0834` | 2 | `["cpsc_2018/g1/A0834", "cpsc_2018/g4/A3493"]` | agree |
| `challenge:cpsc_2018/g2/A1291` | 2 | `["cpsc_2018/g2/A1291", "cpsc_2018_extra/g1/Q0727"]` | conflict |
| `challenge:cpsc_2018/g2/A1476` | 2 | `["cpsc_2018/g2/A1476", "cpsc_2018_extra/g2/Q1377"]` | conflict |
| `challenge:georgia/g1/E00246` | 2 | `["georgia/g1/E00246", "georgia/g1/E00321"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1704` | 2 | `["cpsc_2018_extra/g2/Q1704", "cpsc_2018_extra/g3/Q2117"]` | conflict |
| `challenge:cpsc_2018/g1/A0412` | 2 | `["cpsc_2018/g1/A0412", "cpsc_2018/g7/A6360"]` | agree |
| `challenge:cpsc_2018/g2/A1389` | 2 | `["cpsc_2018/g2/A1389", "cpsc_2018/g5/A4652"]` | agree |
| `challenge:cpsc_2018/g5/A4352` | 2 | `["cpsc_2018/g5/A4352", "cpsc_2018/g6/A5849"]` | agree |
| `challenge:cpsc_2018/g1/A0767` | 2 | `["cpsc_2018/g1/A0767", "cpsc_2018_extra/g3/Q2913"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0686` | 2 | `["cpsc_2018_extra/g1/Q0686", "cpsc_2018_extra/g3/Q2289"]` | conflict |
| `challenge:cpsc_2018/g4/A3167` | 2 | `["cpsc_2018/g4/A3167", "cpsc_2018/g4/A3626"]` | agree |
| `challenge:georgia/g9/E08733` | 2 | `["georgia/g9/E08733", "georgia/g9/E08819"]` | agree |
| `challenge:cpsc_2018/g2/A1559` | 2 | `["cpsc_2018/g2/A1559", "cpsc_2018/g5/A4475"]` | agree |
| `challenge:cpsc_2018/g5/A4201` | 2 | `["cpsc_2018/g5/A4201", "cpsc_2018_extra/g1/Q0648"]` | conflict |
| `challenge:cpsc_2018/g1/A0102` | 2 | `["cpsc_2018/g1/A0102", "cpsc_2018/g5/A4745"]` | agree |
| `challenge:cpsc_2018/g6/A5188` | 2 | `["cpsc_2018/g6/A5188", "cpsc_2018/g6/A5308"]` | agree |
| `challenge:cpsc_2018/g2/A1275` | 2 | `["cpsc_2018/g2/A1275", "cpsc_2018_extra/g2/Q2075"]` | conflict |
| `challenge:cpsc_2018/g2/A1324` | 2 | `["cpsc_2018/g2/A1324", "cpsc_2018/g6/A5978"]` | agree |
| `challenge:cpsc_2018/g2/A1621` | 2 | `["cpsc_2018/g2/A1621", "cpsc_2018/g5/A4223"]` | agree |
| `challenge:cpsc_2018/g3/A2652` | 3 | `["cpsc_2018/g3/A2652", "cpsc_2018/g6/A5074", "cpsc_2018_extra/g2/Q1856"]` | conflict |
| `challenge:cpsc_2018/g3/A2681` | 2 | `["cpsc_2018/g3/A2681", "cpsc_2018_extra/g2/Q1671"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0083` | 2 | `["cpsc_2018_extra/g1/Q0083", "cpsc_2018_extra/g2/Q1587"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1659` | 2 | `["cpsc_2018_extra/g2/Q1659", "cpsc_2018_extra/g4/Q3205"]` | agree |
| `challenge:georgia/g9/E08725` | 2 | `["georgia/g9/E08725", "georgia/g9/E08811"]` | agree |
| `challenge:cpsc_2018/g4/A3596` | 2 | `["cpsc_2018/g4/A3596", "cpsc_2018/g5/A4388"]` | agree |
| `challenge:cpsc_2018/g4/A3197` | 2 | `["cpsc_2018/g4/A3197", "cpsc_2018_extra/g2/Q1524"]` | conflict |
| `challenge:cpsc_2018/g3/A2230` | 3 | `["cpsc_2018/g3/A2230", "cpsc_2018_extra/g3/Q2431", "cpsc_2018_extra/g3/Q3064"]` | conflict |
| `challenge:cpsc_2018/g7/A6757` | 2 | `["cpsc_2018/g7/A6757", "cpsc_2018_extra/g3/Q2904"]` | conflict |
| `challenge:cpsc_2018/g2/A1345` | 3 | `["cpsc_2018/g2/A1345", "cpsc_2018_extra/g3/Q2887", "cpsc_2018_extra/g4/Q3371"]` | conflict |
| `challenge:cpsc_2018/g4/A3432` | 2 | `["cpsc_2018/g4/A3432", "cpsc_2018_extra/g3/Q2410"]` | conflict |
| `challenge:cpsc_2018/g7/A6609` | 2 | `["cpsc_2018/g7/A6609", "cpsc_2018_extra/g2/Q1299"]` | conflict |
| `challenge:georgia/g1/E00260` | 2 | `["georgia/g1/E00260", "georgia/g1/E00334"]` | agree |
| `challenge:cpsc_2018/g3/A2535` | 2 | `["cpsc_2018/g3/A2535", "cpsc_2018/g6/A5193"]` | agree |
| `challenge:cpsc_2018/g2/A1648` | 3 | `["cpsc_2018/g2/A1648", "cpsc_2018/g6/A5115", "cpsc_2018_extra/g1/Q0692"]` | conflict |
| `challenge:georgia/g9/E08737` | 2 | `["georgia/g9/E08737", "georgia/g9/E08779"]` | agree |
| `challenge:cpsc_2018/g4/A3844` | 2 | `["cpsc_2018/g4/A3844", "cpsc_2018_extra/g1/Q0181"]` | conflict |
| `challenge:cpsc_2018/g6/A5629` | 2 | `["cpsc_2018/g6/A5629", "cpsc_2018_extra/g2/Q1035"]` | conflict |
| `challenge:cpsc_2018/g4/A3118` | 2 | `["cpsc_2018/g4/A3118", "cpsc_2018_extra/g2/Q1062"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1876` | 2 | `["cpsc_2018_extra/g2/Q1876", "cpsc_2018_extra/g3/Q2459"]` | conflict |
| `challenge:cpsc_2018/g5/A4922` | 2 | `["cpsc_2018/g5/A4922", "cpsc_2018_extra/g2/Q1759"]` | conflict |
| `challenge:cpsc_2018/g4/A3096` | 2 | `["cpsc_2018/g4/A3096", "cpsc_2018_extra/g3/Q2323"]` | conflict |
| `challenge:cpsc_2018/g6/A5023` | 2 | `["cpsc_2018/g6/A5023", "cpsc_2018_extra/g2/Q1652"]` | conflict |
| `challenge:cpsc_2018/g4/A3533` | 2 | `["cpsc_2018/g4/A3533", "cpsc_2018_extra/g2/Q1871"]` | conflict |
| `challenge:cpsc_2018/g2/A1398` | 2 | `["cpsc_2018/g2/A1398", "cpsc_2018_extra/g2/Q1158"]` | conflict |
| `challenge:cpsc_2018/g2/A1870` | 2 | `["cpsc_2018/g2/A1870", "cpsc_2018/g5/A4331"]` | agree |
| `challenge:cpsc_2018/g1/A0163` | 2 | `["cpsc_2018/g1/A0163", "cpsc_2018/g4/A3620"]` | agree |
| `challenge:cpsc_2018/g3/A2800` | 2 | `["cpsc_2018/g3/A2800", "cpsc_2018_extra/g3/Q2076"]` | conflict |
| `challenge:georgia/g9/E08745` | 2 | `["georgia/g9/E08745", "georgia/g9/E08787"]` | agree |
| `challenge:cpsc_2018/g5/A4455` | 2 | `["cpsc_2018/g5/A4455", "cpsc_2018_extra/g3/Q2681"]` | conflict |
| `challenge:cpsc_2018/g1/A0720` | 2 | `["cpsc_2018/g1/A0720", "cpsc_2018_extra/g2/Q1300"]` | conflict |
| `challenge:cpsc_2018/g1/A0857` | 2 | `["cpsc_2018/g1/A0857", "cpsc_2018/g5/A4178"]` | agree |
| `challenge:cpsc_2018/g1/A0633` | 2 | `["cpsc_2018/g1/A0633", "cpsc_2018_extra/g4/Q3321"]` | conflict |
| `challenge:cpsc_2018/g1/A0920` | 2 | `["cpsc_2018/g1/A0920", "cpsc_2018_extra/g4/Q3337"]` | conflict |
| `challenge:cpsc_2018/g2/A1120` | 2 | `["cpsc_2018/g2/A1120", "cpsc_2018_extra/g1/Q0316"]` | conflict |
| `challenge:cpsc_2018/g4/A3798` | 2 | `["cpsc_2018/g4/A3798", "cpsc_2018/g5/A4753"]` | agree |
| `challenge:cpsc_2018/g5/A4964` | 2 | `["cpsc_2018/g5/A4964", "cpsc_2018/g7/A6816"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1170` | 2 | `["cpsc_2018_extra/g2/Q1170", "cpsc_2018_extra/g2/Q1726"]` | conflict |
| `challenge:cpsc_2018/g7/A6530` | 2 | `["cpsc_2018/g7/A6530", "cpsc_2018_extra/g1/Q0910"]` | conflict |
| `challenge:cpsc_2018/g2/A1852` | 2 | `["cpsc_2018/g2/A1852", "cpsc_2018/g3/A2653"]` | agree |
| `challenge:cpsc_2018/g2/A1514` | 2 | `["cpsc_2018/g2/A1514", "cpsc_2018/g7/A6396"]` | agree |
| `challenge:georgia/g9/E08716` | 2 | `["georgia/g9/E08716", "georgia/g9/E08806"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0029` | 2 | `["cpsc_2018_extra/g1/Q0029", "cpsc_2018_extra/g1/Q0391"]` | agree |
| `challenge:cpsc_2018/g2/A1626` | 2 | `["cpsc_2018/g2/A1626", "cpsc_2018_extra/g4/Q3450"]` | conflict |
| `challenge:cpsc_2018/g1/A0865` | 2 | `["cpsc_2018/g1/A0865", "cpsc_2018_extra/g1/Q0995"]` | conflict |
| `challenge:georgia/g7/E06891` | 2 | `["georgia/g7/E06891", "georgia/g7/E06907"]` | agree |
| `challenge:cpsc_2018/g5/A4476` | 2 | `["cpsc_2018/g5/A4476", "cpsc_2018_extra/g2/Q1879"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1196` | 2 | `["cpsc_2018_extra/g2/Q1196", "cpsc_2018_extra/g3/Q2534"]` | conflict |
| `challenge:cpsc_2018/g4/A3639` | 2 | `["cpsc_2018/g4/A3639", "cpsc_2018_extra/g3/Q2282"]` | conflict |
| `challenge:georgia/g10/E09385` | 3 | `["georgia/g10/E09385", "georgia/g10/E09395", "georgia/g10/E09399"]` | agree |
| `challenge:cpsc_2018/g3/A2607` | 2 | `["cpsc_2018/g3/A2607", "cpsc_2018/g4/A3294"]` | agree |
| `challenge:georgia/g1/E00496` | 2 | `["georgia/g1/E00496", "georgia/g1/E00511"]` | agree |
| `challenge:cpsc_2018_extra/g3/Q2745` | 2 | `["cpsc_2018_extra/g3/Q2745", "cpsc_2018_extra/g3/Q3084"]` | agree |
| `challenge:cpsc_2018/g7/A6847` | 2 | `["cpsc_2018/g7/A6847", "cpsc_2018_extra/g3/Q2412"]` | agree |
| `challenge:cpsc_2018/g1/A0353` | 2 | `["cpsc_2018/g1/A0353", "cpsc_2018/g7/A6024"]` | agree |
| `challenge:cpsc_2018/g1/A0619` | 2 | `["cpsc_2018/g1/A0619", "cpsc_2018_extra/g2/Q1070"]` | conflict |
| `challenge:cpsc_2018/g4/A3853` | 2 | `["cpsc_2018/g4/A3853", "cpsc_2018_extra/g1/Q0984"]` | conflict |
| `challenge:cpsc_2018/g1/A0061` | 2 | `["cpsc_2018/g1/A0061", "cpsc_2018_extra/g4/Q3176"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1617` | 3 | `["cpsc_2018_extra/g2/Q1617", "cpsc_2018_extra/g3/Q2893", "cpsc_2018_extra/g4/Q3122"]` | conflict |
| `challenge:cpsc_2018/g4/A3210` | 2 | `["cpsc_2018/g4/A3210", "cpsc_2018_extra/g2/Q1167"]` | conflict |
| `challenge:cpsc_2018/g4/A3946` | 2 | `["cpsc_2018/g4/A3946", "cpsc_2018_extra/g1/Q0754"]` | conflict |
| `challenge:cpsc_2018/g2/A1228` | 2 | `["cpsc_2018/g2/A1228", "cpsc_2018/g6/A5874"]` | agree |
| `challenge:cpsc_2018/g4/A3685` | 2 | `["cpsc_2018/g4/A3685", "cpsc_2018_extra/g2/Q1794"]` | conflict |
| `challenge:cpsc_2018/g1/A0697` | 2 | `["cpsc_2018/g1/A0697", "cpsc_2018_extra/g3/Q2834"]` | conflict |
| `challenge:georgia/g10/E09979` | 2 | `["georgia/g10/E09979", "georgia/g10/E09992"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0562` | 2 | `["cpsc_2018_extra/g1/Q0562", "cpsc_2018_extra/g3/Q2847"]` | agree |
| `challenge:cpsc_2018/g5/A4740` | 2 | `["cpsc_2018/g5/A4740", "cpsc_2018_extra/g3/Q2500"]` | conflict |
| `challenge:cpsc_2018/g1/A0439` | 2 | `["cpsc_2018/g1/A0439", "cpsc_2018/g6/A5051"]` | agree |
| `challenge:cpsc_2018/g3/A2618` | 2 | `["cpsc_2018/g3/A2618", "cpsc_2018/g7/A6320"]` | agree |
| `challenge:cpsc_2018/g4/A3652` | 2 | `["cpsc_2018/g4/A3652", "cpsc_2018/g4/A3740"]` | agree |
| `challenge:cpsc_2018/g1/A0407` | 2 | `["cpsc_2018/g1/A0407", "cpsc_2018/g3/A2079"]` | agree |
| `challenge:cpsc_2018/g3/A2851` | 2 | `["cpsc_2018/g3/A2851", "cpsc_2018_extra/g2/Q1122"]` | conflict |
| `challenge:cpsc_2018_extra/g4/Q3252` | 2 | `["cpsc_2018_extra/g4/Q3252", "cpsc_2018_extra/g4/Q3435"]` | agree |
| `challenge:georgia/g9/E08747` | 2 | `["georgia/g9/E08747", "georgia/g9/E08789"]` | agree |
| `challenge:cpsc_2018/g6/A5837` | 2 | `["cpsc_2018/g6/A5837", "cpsc_2018_extra/g1/Q0767"]` | conflict |
| `challenge:cpsc_2018/g3/A2964` | 2 | `["cpsc_2018/g3/A2964", "cpsc_2018/g6/A5263"]` | agree |
| `challenge:georgia/g1/E00941` | 2 | `["georgia/g1/E00941", "georgia/g1/E00951"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0836` | 2 | `["cpsc_2018_extra/g1/Q0836", "cpsc_2018_extra/g2/Q1840"]` | conflict |
| `challenge:georgia/g1/E00437` | 2 | `["georgia/g1/E00437", "georgia/g1/E00438"]` | agree |
| `challenge:cpsc_2018/g7/A6138` | 2 | `["cpsc_2018/g7/A6138", "cpsc_2018/g7/A6798"]` | agree |
| `challenge:cpsc_2018/g3/A2392` | 2 | `["cpsc_2018/g3/A2392", "cpsc_2018/g7/A6152"]` | agree |
| `challenge:cpsc_2018/g1/A0469` | 3 | `["cpsc_2018/g1/A0469", "cpsc_2018_extra/g3/Q2387", "cpsc_2018_extra/g3/Q3087"]` | conflict |
| `challenge:cpsc_2018/g1/A0396` | 4 | `["cpsc_2018/g1/A0396", "cpsc_2018/g2/A1814", "cpsc_2018/g4/A3412", "cpsc_2018/g5/A4227"]` | agree |
| `challenge:cpsc_2018/g6/A5884` | 2 | `["cpsc_2018/g6/A5884", "cpsc_2018_extra/g3/Q2791"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0198` | 2 | `["cpsc_2018_extra/g1/Q0198", "cpsc_2018_extra/g3/Q2902"]` | conflict |
| `challenge:cpsc_2018/g1/A0887` | 2 | `["cpsc_2018/g1/A0887", "cpsc_2018_extra/g3/Q2701"]` | conflict |
| `challenge:cpsc_2018/g6/A5843` | 2 | `["cpsc_2018/g6/A5843", "cpsc_2018/g7/A6856"]` | agree |
| `challenge:cpsc_2018/g4/A3917` | 2 | `["cpsc_2018/g4/A3917", "cpsc_2018_extra/g2/Q1141"]` | conflict |
| `challenge:georgia/g10/E09431` | 2 | `["georgia/g10/E09431", "georgia/g10/E09438"]` | agree |
| `challenge:cpsc_2018/g1/A0630` | 2 | `["cpsc_2018/g1/A0630", "cpsc_2018_extra/g3/Q2118"]` | conflict |
| `challenge:cpsc_2018/g1/A0667` | 2 | `["cpsc_2018/g1/A0667", "cpsc_2018/g5/A4829"]` | agree |
| `challenge:georgia/g9/E08749` | 2 | `["georgia/g9/E08749", "georgia/g9/E08790"]` | agree |
| `challenge:georgia/g9/E08717` | 2 | `["georgia/g9/E08717", "georgia/g9/E08767"]` | agree |
| `challenge:cpsc_2018/g2/A1774` | 2 | `["cpsc_2018/g2/A1774", "cpsc_2018/g6/A5443"]` | agree |
| `challenge:cpsc_2018/g1/A0261` | 2 | `["cpsc_2018/g1/A0261", "cpsc_2018_extra/g2/Q1308"]` | conflict |
| `challenge:cpsc_2018/g2/A1073` | 2 | `["cpsc_2018/g2/A1073", "cpsc_2018/g7/A6099"]` | agree |
| `challenge:cpsc_2018/g6/A5005` | 2 | `["cpsc_2018/g6/A5005", "cpsc_2018_extra/g1/Q0968"]` | conflict |
| `challenge:cpsc_2018/g1/A0685` | 2 | `["cpsc_2018/g1/A0685", "cpsc_2018/g4/A3512"]` | agree |
| `challenge:georgia/g9/E08730` | 2 | `["georgia/g9/E08730", "georgia/g9/E08774"]` | agree |
| `challenge:cpsc_2018/g1/A0079` | 2 | `["cpsc_2018/g1/A0079", "cpsc_2018/g3/A2565"]` | agree |
| `challenge:cpsc_2018/g6/A5776` | 2 | `["cpsc_2018/g6/A5776", "cpsc_2018_extra/g3/Q2942"]` | conflict |
| `challenge:cpsc_2018/g5/A4710` | 2 | `["cpsc_2018/g5/A4710", "cpsc_2018/g5/A4919"]` | agree |
| `challenge:georgia/g10/E09380` | 3 | `["georgia/g10/E09380", "georgia/g10/E09388", "georgia/g10/E09396"]` | agree |
| `challenge:cpsc_2018/g2/A1290` | 2 | `["cpsc_2018/g2/A1290", "cpsc_2018_extra/g3/Q2512"]` | conflict |
| `challenge:georgia/g11/E10010` | 2 | `["georgia/g11/E10010", "georgia/g11/E10027"]` | agree |
| `challenge:cpsc_2018/g5/A4894` | 2 | `["cpsc_2018/g5/A4894", "cpsc_2018_extra/g4/Q3209"]` | conflict |
| `challenge:cpsc_2018/g7/A6279` | 2 | `["cpsc_2018/g7/A6279", "cpsc_2018_extra/g1/Q0884"]` | conflict |
| `challenge:georgia/g10/E09429` | 2 | `["georgia/g10/E09429", "georgia/g10/E09436"]` | agree |
| `challenge:georgia/g10/E09435` | 2 | `["georgia/g10/E09435", "georgia/g10/E09443"]` | agree |
| `challenge:cpsc_2018/g2/A1041` | 3 | `["cpsc_2018/g2/A1041", "cpsc_2018/g3/A2176", "cpsc_2018_extra/g2/Q1179"]` | conflict |
| `challenge:cpsc_2018/g3/A2267` | 2 | `["cpsc_2018/g3/A2267", "cpsc_2018/g5/A4277"]` | agree |
| `challenge:cpsc_2018/g4/A3224` | 2 | `["cpsc_2018/g4/A3224", "cpsc_2018/g6/A5815"]` | agree |
| `challenge:cpsc_2018/g6/A5492` | 2 | `["cpsc_2018/g6/A5492", "cpsc_2018_extra/g3/Q2453"]` | agree |
| `challenge:cpsc_2018/g2/A1196` | 2 | `["cpsc_2018/g2/A1196", "cpsc_2018_extra/g2/Q1805"]` | conflict |
| `challenge:cpsc_2018/g1/A0504` | 2 | `["cpsc_2018/g1/A0504", "cpsc_2018_extra/g1/Q0183"]` | conflict |
| `challenge:cpsc_2018/g3/A2602` | 2 | `["cpsc_2018/g3/A2602", "cpsc_2018/g4/A3589"]` | agree |
| `challenge:cpsc_2018/g1/A0881` | 2 | `["cpsc_2018/g1/A0881", "cpsc_2018/g6/A5282"]` | agree |
| `challenge:cpsc_2018/g2/A1859` | 2 | `["cpsc_2018/g2/A1859", "cpsc_2018/g4/A3483"]` | agree |
| `challenge:cpsc_2018/g1/A0093` | 2 | `["cpsc_2018/g1/A0093", "cpsc_2018_extra/g1/Q0813"]` | conflict |
| `challenge:cpsc_2018/g7/A6220` | 2 | `["cpsc_2018/g7/A6220", "cpsc_2018/g7/A6486"]` | agree |
| `challenge:cpsc_2018/g6/A5092` | 2 | `["cpsc_2018/g6/A5092", "cpsc_2018_extra/g2/Q1594"]` | conflict |
| `challenge:cpsc_2018/g3/A2278` | 2 | `["cpsc_2018/g3/A2278", "cpsc_2018/g6/A5135"]` | agree |
| `challenge:georgia/g1/E00245` | 2 | `["georgia/g1/E00245", "georgia/g1/E00319"]` | agree |
| `challenge:cpsc_2018/g2/A1135` | 2 | `["cpsc_2018/g2/A1135", "cpsc_2018/g4/A3252"]` | agree |
| `challenge:cpsc_2018/g4/A3024` | 2 | `["cpsc_2018/g4/A3024", "cpsc_2018/g6/A5968"]` | agree |
| `challenge:cpsc_2018/g1/A0563` | 2 | `["cpsc_2018/g1/A0563", "cpsc_2018/g2/A1094"]` | agree |
| `challenge:cpsc_2018/g6/A5439` | 2 | `["cpsc_2018/g6/A5439", "cpsc_2018_extra/g3/Q3002"]` | conflict |
| `challenge:cpsc_2018/g2/A1860` | 2 | `["cpsc_2018/g2/A1860", "cpsc_2018/g6/A5060"]` | agree |
| `challenge:cpsc_2018/g3/A2747` | 2 | `["cpsc_2018/g3/A2747", "cpsc_2018_extra/g3/Q3101"]` | conflict |
| `challenge:cpsc_2018/g2/A1856` | 2 | `["cpsc_2018/g2/A1856", "cpsc_2018_extra/g3/Q2235"]` | conflict |
| `challenge:cpsc_2018/g5/A4524` | 2 | `["cpsc_2018/g5/A4524", "cpsc_2018_extra/g2/Q1550"]` | conflict |
| `challenge:cpsc_2018/g7/A6869` | 2 | `["cpsc_2018/g7/A6869", "cpsc_2018_extra/g2/Q1762"]` | conflict |
| `challenge:cpsc_2018/g7/A6247` | 2 | `["cpsc_2018/g7/A6247", "cpsc_2018_extra/g1/Q0538"]` | conflict |
| `challenge:cpsc_2018/g6/A5929` | 3 | `["cpsc_2018/g6/A5929", "cpsc_2018/g7/A6527", "cpsc_2018_extra/g2/Q1564"]` | conflict |
| `challenge:cpsc_2018/g5/A4565` | 2 | `["cpsc_2018/g5/A4565", "cpsc_2018/g7/A6302"]` | agree |
| `challenge:cpsc_2018/g4/A3433` | 2 | `["cpsc_2018/g4/A3433", "cpsc_2018_extra/g2/Q1734"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0508` | 2 | `["cpsc_2018_extra/g1/Q0508", "cpsc_2018_extra/g4/Q3231"]` | agree |
| `challenge:cpsc_2018/g2/A1225` | 2 | `["cpsc_2018/g2/A1225", "cpsc_2018_extra/g4/Q3342"]` | conflict |
| `challenge:cpsc_2018/g1/A0205` | 2 | `["cpsc_2018/g1/A0205", "cpsc_2018_extra/g1/Q1026"]` | conflict |
| `challenge:cpsc_2018/g2/A1657` | 2 | `["cpsc_2018/g2/A1657", "cpsc_2018_extra/g4/Q3112"]` | conflict |
| `challenge:georgia/g1/E00233` | 2 | `["georgia/g1/E00233", "georgia/g1/E00304"]` | agree |
| `challenge:cpsc_2018/g2/A1298` | 2 | `["cpsc_2018/g2/A1298", "cpsc_2018/g5/A4308"]` | agree |
| `challenge:cpsc_2018/g2/A1074` | 2 | `["cpsc_2018/g2/A1074", "cpsc_2018/g6/A5885"]` | agree |
| `challenge:cpsc_2018/g7/A6060` | 2 | `["cpsc_2018/g7/A6060", "cpsc_2018_extra/g2/Q1860"]` | conflict |
| `challenge:cpsc_2018/g7/A6191` | 2 | `["cpsc_2018/g7/A6191", "cpsc_2018_extra/g2/Q1320"]` | conflict |
| `challenge:cpsc_2018/g3/A2213` | 2 | `["cpsc_2018/g3/A2213", "cpsc_2018_extra/g4/Q3316"]` | conflict |
| `challenge:cpsc_2018_extra/g3/Q2176` | 2 | `["cpsc_2018_extra/g3/Q2176", "cpsc_2018_extra/g3/Q2612"]` | conflict |
| `challenge:cpsc_2018/g2/A1003` | 2 | `["cpsc_2018/g2/A1003", "cpsc_2018/g6/A5231"]` | agree |
| `challenge:cpsc_2018/g3/A2790` | 2 | `["cpsc_2018/g3/A2790", "cpsc_2018_extra/g1/Q0702"]` | conflict |
| `challenge:cpsc_2018/g2/A1839` | 2 | `["cpsc_2018/g2/A1839", "cpsc_2018_extra/g3/Q2530"]` | conflict |
| `challenge:cpsc_2018/g4/A3262` | 2 | `["cpsc_2018/g4/A3262", "cpsc_2018/g5/A4481"]` | agree |
| `challenge:cpsc_2018/g2/A1033` | 2 | `["cpsc_2018/g2/A1033", "cpsc_2018_extra/g1/Q0013"]` | conflict |
| `challenge:cpsc_2018/g2/A1081` | 2 | `["cpsc_2018/g2/A1081", "cpsc_2018/g2/A1143"]` | agree |
| `challenge:cpsc_2018/g1/A0877` | 2 | `["cpsc_2018/g1/A0877", "cpsc_2018/g2/A1408"]` | agree |
| `challenge:cpsc_2018/g1/A0791` | 2 | `["cpsc_2018/g1/A0791", "cpsc_2018_extra/g1/Q0394"]` | conflict |
| `challenge:georgia/g9/E08743` | 2 | `["georgia/g9/E08743", "georgia/g9/E08826"]` | agree |
| `challenge:cpsc_2018/g1/A0244` | 2 | `["cpsc_2018/g1/A0244", "cpsc_2018_extra/g4/Q3296"]` | conflict |
| `challenge:cpsc_2018/g2/A1027` | 2 | `["cpsc_2018/g2/A1027", "cpsc_2018/g6/A5799"]` | agree |
| `challenge:cpsc_2018/g3/A2877` | 2 | `["cpsc_2018/g3/A2877", "cpsc_2018/g6/A5441"]` | agree |
| `challenge:cpsc_2018/g6/A5979` | 2 | `["cpsc_2018/g6/A5979", "cpsc_2018_extra/g1/Q0461"]` | conflict |
| `challenge:cpsc_2018/g6/A5215` | 2 | `["cpsc_2018/g6/A5215", "cpsc_2018/g6/A5650"]` | agree |
| `challenge:cpsc_2018/g1/A0009` | 2 | `["cpsc_2018/g1/A0009", "cpsc_2018_extra/g4/Q3490"]` | conflict |
| `challenge:georgia/g10/E09981` | 2 | `["georgia/g10/E09981", "georgia/g10/E09993"]` | agree |
| `challenge:cpsc_2018/g5/A4688` | 2 | `["cpsc_2018/g5/A4688", "cpsc_2018_extra/g2/Q1072"]` | conflict |
| `challenge:cpsc_2018/g4/A3931` | 2 | `["cpsc_2018/g4/A3931", "cpsc_2018_extra/g3/Q2628"]` | conflict |
| `challenge:cpsc_2018/g3/A2581` | 2 | `["cpsc_2018/g3/A2581", "cpsc_2018/g6/A5190"]` | agree |
| `challenge:cpsc_2018/g1/A0078` | 3 | `["cpsc_2018/g1/A0078", "cpsc_2018/g4/A3730", "cpsc_2018/g7/A6550"]` | agree |
| `challenge:cpsc_2018/g2/A1737` | 2 | `["cpsc_2018/g2/A1737", "cpsc_2018_extra/g1/Q0585"]` | conflict |
| `challenge:cpsc_2018/g5/A4231` | 2 | `["cpsc_2018/g5/A4231", "cpsc_2018/g5/A4300"]` | agree |
| `challenge:cpsc_2018/g1/A0328` | 2 | `["cpsc_2018/g1/A0328", "cpsc_2018_extra/g1/Q0972"]` | conflict |
| `challenge:cpsc_2018/g4/A3949` | 2 | `["cpsc_2018/g4/A3949", "cpsc_2018/g7/A6038"]` | agree |
| `challenge:cpsc_2018/g3/A2343` | 2 | `["cpsc_2018/g3/A2343", "cpsc_2018_extra/g2/Q2028"]` | agree |
| `challenge:georgia/g9/E08738` | 2 | `["georgia/g9/E08738", "georgia/g9/E08780"]` | agree |
| `challenge:georgia/g1/E00944` | 2 | `["georgia/g1/E00944", "georgia/g1/E00956"]` | agree |
| `challenge:cpsc_2018/g6/A5255` | 2 | `["cpsc_2018/g6/A5255", "cpsc_2018_extra/g3/Q2539"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0894` | 2 | `["cpsc_2018_extra/g1/Q0894", "cpsc_2018_extra/g2/Q1491"]` | agree |
| `challenge:cpsc_2018/g7/A6457` | 2 | `["cpsc_2018/g7/A6457", "cpsc_2018_extra/g1/Q0026"]` | conflict |
| `challenge:cpsc_2018/g4/A3678` | 2 | `["cpsc_2018/g4/A3678", "cpsc_2018/g6/A5362"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1668` | 2 | `["cpsc_2018_extra/g2/Q1668", "cpsc_2018_extra/g4/Q3154"]` | agree |
| `challenge:cpsc_2018/g2/A1065` | 2 | `["cpsc_2018/g2/A1065", "cpsc_2018/g3/A2107"]` | agree |
| `challenge:georgia/g11/E10005` | 2 | `["georgia/g11/E10005", "georgia/g11/E10023"]` | agree |
| `challenge:georgia/g1/E00224` | 2 | `["georgia/g1/E00224", "georgia/g1/E00301"]` | agree |
| `challenge:cpsc_2018/g1/A0277` | 2 | `["cpsc_2018/g1/A0277", "cpsc_2018/g3/A2309"]` | agree |
| `challenge:cpsc_2018/g2/A1043` | 2 | `["cpsc_2018/g2/A1043", "cpsc_2018/g2/A1185"]` | agree |
| `challenge:cpsc_2018/g4/A3200` | 2 | `["cpsc_2018/g4/A3200", "cpsc_2018_extra/g3/Q2165"]` | conflict |
| `challenge:cpsc_2018/g4/A3979` | 2 | `["cpsc_2018/g4/A3979", "cpsc_2018/g4/A3995"]` | agree |
| `challenge:cpsc_2018/g5/A4734` | 2 | `["cpsc_2018/g5/A4734", "cpsc_2018_extra/g1/Q0474"]` | conflict |
| `challenge:cpsc_2018/g4/A3397` | 2 | `["cpsc_2018/g4/A3397", "cpsc_2018_extra/g2/Q2008"]` | conflict |
| `challenge:cpsc_2018/g1/A0854` | 2 | `["cpsc_2018/g1/A0854", "cpsc_2018/g7/A6817"]` | agree |
| `challenge:cpsc_2018/g3/A2659` | 2 | `["cpsc_2018/g3/A2659", "cpsc_2018_extra/g3/Q2560"]` | conflict |
| `challenge:cpsc_2018/g2/A1164` | 2 | `["cpsc_2018/g2/A1164", "cpsc_2018/g5/A4245"]` | agree |
| `challenge:cpsc_2018/g2/A1958` | 2 | `["cpsc_2018/g2/A1958", "cpsc_2018_extra/g3/Q2905"]` | conflict |
| `challenge:cpsc_2018/g3/A2699` | 2 | `["cpsc_2018/g3/A2699", "cpsc_2018/g7/A6176"]` | agree |
| `challenge:cpsc_2018/g2/A1061` | 2 | `["cpsc_2018/g2/A1061", "cpsc_2018/g3/A2027"]` | agree |
| `challenge:cpsc_2018/g1/A0978` | 2 | `["cpsc_2018/g1/A0978", "cpsc_2018_extra/g2/Q1337"]` | conflict |
| `challenge:georgia/g9/E08726` | 2 | `["georgia/g9/E08726", "georgia/g9/E08812"]` | agree |
| `challenge:cpsc_2018/g3/A2515` | 2 | `["cpsc_2018/g3/A2515", "cpsc_2018_extra/g3/Q2636"]` | conflict |
| `challenge:cpsc_2018/g4/A3163` | 2 | `["cpsc_2018/g4/A3163", "cpsc_2018_extra/g4/Q3470"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1490` | 2 | `["cpsc_2018_extra/g2/Q1490", "cpsc_2018_extra/g3/Q2865"]` | agree |
| `challenge:cpsc_2018/g1/A0218` | 2 | `["cpsc_2018/g1/A0218", "cpsc_2018/g7/A6148"]` | agree |
| `challenge:cpsc_2018/g4/A3270` | 3 | `["cpsc_2018/g4/A3270", "cpsc_2018_extra/g1/Q0863", "cpsc_2018_extra/g2/Q1335"]` | conflict |
| `challenge:cpsc_2018/g7/A6613` | 2 | `["cpsc_2018/g7/A6613", "cpsc_2018_extra/g3/Q2163"]` | conflict |
| `challenge:cpsc_2018/g2/A1818` | 2 | `["cpsc_2018/g2/A1818", "cpsc_2018/g6/A5222"]` | agree |
| `challenge:cpsc_2018/g3/A2256` | 2 | `["cpsc_2018/g3/A2256", "cpsc_2018/g6/A5412"]` | agree |
| `challenge:cpsc_2018/g4/A3985` | 2 | `["cpsc_2018/g4/A3985", "cpsc_2018_extra/g2/Q1379"]` | conflict |
| `challenge:cpsc_2018/g3/A2431` | 2 | `["cpsc_2018/g3/A2431", "cpsc_2018/g7/A6714"]` | agree |
| `challenge:cpsc_2018/g3/A2486` | 2 | `["cpsc_2018/g3/A2486", "cpsc_2018/g6/A5087"]` | agree |
| `challenge:cpsc_2018/g7/A6018` | 2 | `["cpsc_2018/g7/A6018", "cpsc_2018_extra/g3/Q2662"]` | conflict |
| `challenge:georgia/g9/E08757` | 2 | `["georgia/g9/E08757", "georgia/g9/E08836"]` | agree |
| `challenge:cpsc_2018/g7/A6526` | 2 | `["cpsc_2018/g7/A6526", "cpsc_2018_extra/g2/Q1160"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0947` | 2 | `["cpsc_2018_extra/g1/Q0947", "cpsc_2018_extra/g2/Q1104"]` | agree |
| `challenge:cpsc_2018/g2/A1991` | 2 | `["cpsc_2018/g2/A1991", "cpsc_2018_extra/g3/Q2164"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0400` | 2 | `["cpsc_2018_extra/g1/Q0400", "cpsc_2018_extra/g3/Q2961"]` | agree |
| `challenge:cpsc_2018/g6/A5159` | 2 | `["cpsc_2018/g6/A5159", "cpsc_2018_extra/g3/Q2572"]` | conflict |
| `challenge:cpsc_2018/g4/A3309` | 2 | `["cpsc_2018/g4/A3309", "cpsc_2018/g5/A4039"]` | agree |
| `challenge:cpsc_2018/g6/A5162` | 2 | `["cpsc_2018/g6/A5162", "cpsc_2018_extra/g1/Q0184"]` | conflict |
| `challenge:cpsc_2018/g2/A1328` | 2 | `["cpsc_2018/g2/A1328", "cpsc_2018/g3/A2078"]` | agree |
| `challenge:cpsc_2018/g2/A1598` | 2 | `["cpsc_2018/g2/A1598", "cpsc_2018_extra/g2/Q1067"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0776` | 2 | `["cpsc_2018_extra/g1/Q0776", "cpsc_2018_extra/g4/Q3546"]` | agree |
| `challenge:cpsc_2018/g2/A1055` | 2 | `["cpsc_2018/g2/A1055", "cpsc_2018/g7/A6473"]` | agree |
| `challenge:cpsc_2018/g5/A4338` | 2 | `["cpsc_2018/g5/A4338", "cpsc_2018_extra/g1/Q0828"]` | agree |
| `challenge:cpsc_2018/g7/A6222` | 2 | `["cpsc_2018/g7/A6222", "cpsc_2018_extra/g3/Q2122"]` | conflict |
| `challenge:cpsc_2018/g3/A2504` | 2 | `["cpsc_2018/g3/A2504", "cpsc_2018_extra/g2/Q1689"]` | conflict |
| `challenge:cpsc_2018/g6/A5230` | 2 | `["cpsc_2018/g6/A5230", "cpsc_2018_extra/g3/Q2246"]` | conflict |
| `challenge:cpsc_2018/g6/A5828` | 2 | `["cpsc_2018/g6/A5828", "cpsc_2018_extra/g3/Q2177"]` | conflict |
| `challenge:cpsc_2018/g6/A5973` | 2 | `["cpsc_2018/g6/A5973", "cpsc_2018_extra/g1/Q0223"]` | conflict |
| `challenge:cpsc_2018/g2/A1678` | 2 | `["cpsc_2018/g2/A1678", "cpsc_2018/g7/A6177"]` | agree |
| `challenge:cpsc_2018/g6/A5251` | 2 | `["cpsc_2018/g6/A5251", "cpsc_2018/g7/A6161"]` | agree |
| `challenge:cpsc_2018/g3/A2307` | 2 | `["cpsc_2018/g3/A2307", "cpsc_2018_extra/g3/Q2645"]` | conflict |
| `challenge:cpsc_2018/g6/A5673` | 2 | `["cpsc_2018/g6/A5673", "cpsc_2018_extra/g4/Q3436"]` | conflict |
| `challenge:cpsc_2018/g4/A3192` | 2 | `["cpsc_2018/g4/A3192", "cpsc_2018_extra/g2/Q1797"]` | conflict |
| `challenge:georgia/g1/E00244` | 2 | `["georgia/g1/E00244", "georgia/g1/E00318"]` | agree |
| `challenge:georgia/g10/E09945` | 2 | `["georgia/g10/E09945", "georgia/g11/E10335"]` | agree |
| `challenge:cpsc_2018/g7/A6092` | 2 | `["cpsc_2018/g7/A6092", "cpsc_2018/g7/A6872"]` | agree |
| `challenge:cpsc_2018/g7/A6648` | 2 | `["cpsc_2018/g7/A6648", "cpsc_2018_extra/g4/Q3485"]` | conflict |
| `challenge:cpsc_2018/g2/A1575` | 2 | `["cpsc_2018/g2/A1575", "cpsc_2018_extra/g2/Q1234"]` | conflict |
| `challenge:cpsc_2018/g1/A0593` | 2 | `["cpsc_2018/g1/A0593", "cpsc_2018/g5/A4567"]` | agree |
| `challenge:cpsc_2018/g6/A5648` | 2 | `["cpsc_2018/g6/A5648", "cpsc_2018_extra/g1/Q0495"]` | conflict |
| `challenge:cpsc_2018/g3/A2474` | 2 | `["cpsc_2018/g3/A2474", "cpsc_2018_extra/g1/Q0335"]` | conflict |
| `challenge:cpsc_2018/g7/A6728` | 2 | `["cpsc_2018/g7/A6728", "cpsc_2018_extra/g3/Q2998"]` | conflict |
| `challenge:cpsc_2018/g2/A1677` | 2 | `["cpsc_2018/g2/A1677", "cpsc_2018_extra/g2/Q1937"]` | conflict |
| `challenge:cpsc_2018/g4/A3268` | 2 | `["cpsc_2018/g4/A3268", "cpsc_2018_extra/g4/Q3266"]` | conflict |
| `challenge:cpsc_2018/g6/A5681` | 2 | `["cpsc_2018/g6/A5681", "cpsc_2018_extra/g2/Q2057"]` | conflict |
| `challenge:georgia/g1/E00497` | 2 | `["georgia/g1/E00497", "georgia/g1/E00512"]` | agree |
| `challenge:cpsc_2018/g1/A0661` | 2 | `["cpsc_2018/g1/A0661", "cpsc_2018/g3/A2935"]` | agree |
| `challenge:cpsc_2018/g4/A3507` | 2 | `["cpsc_2018/g4/A3507", "cpsc_2018/g6/A5794"]` | agree |
| `challenge:cpsc_2018/g1/A0884` | 2 | `["cpsc_2018/g1/A0884", "cpsc_2018/g5/A4817"]` | agree |
| `challenge:cpsc_2018/g7/A6662` | 2 | `["cpsc_2018/g7/A6662", "cpsc_2018_extra/g2/Q1495"]` | conflict |
| `challenge:cpsc_2018/g2/A1322` | 2 | `["cpsc_2018/g2/A1322", "cpsc_2018_extra/g4/Q3496"]` | conflict |
| `challenge:cpsc_2018/g5/A4459` | 2 | `["cpsc_2018/g5/A4459", "cpsc_2018/g5/A4960"]` | agree |
| `challenge:cpsc_2018/g1/A0971` | 2 | `["cpsc_2018/g1/A0971", "cpsc_2018/g5/A4629"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0188` | 2 | `["cpsc_2018_extra/g1/Q0188", "cpsc_2018_extra/g4/Q3310"]` | conflict |
| `challenge:cpsc_2018/g4/A3264` | 2 | `["cpsc_2018/g4/A3264", "cpsc_2018/g6/A5823"]` | agree |
| `challenge:cpsc_2018/g5/A4782` | 2 | `["cpsc_2018/g5/A4782", "cpsc_2018_extra/g2/Q1666"]` | agree |
| `challenge:cpsc_2018/g5/A4128` | 2 | `["cpsc_2018/g5/A4128", "cpsc_2018/g7/A6564"]` | agree |
| `challenge:cpsc_2018/g3/A2541` | 2 | `["cpsc_2018/g3/A2541", "cpsc_2018/g7/A6008"]` | agree |
| `challenge:cpsc_2018/g6/A5877` | 2 | `["cpsc_2018/g6/A5877", "cpsc_2018_extra/g1/Q0772"]` | conflict |
| `challenge:cpsc_2018/g2/A1504` | 2 | `["cpsc_2018/g2/A1504", "cpsc_2018_extra/g2/Q1389"]` | conflict |
| `challenge:cpsc_2018/g2/A1516` | 2 | `["cpsc_2018/g2/A1516", "cpsc_2018_extra/g3/Q2396"]` | conflict |
| `challenge:cpsc_2018_extra/g3/Q2270` | 2 | `["cpsc_2018_extra/g3/Q2270", "cpsc_2018_extra/g3/Q2478"]` | conflict |
| `challenge:cpsc_2018/g7/A6069` | 3 | `["cpsc_2018/g7/A6069", "cpsc_2018_extra/g1/Q0799", "cpsc_2018_extra/g3/Q2869"]` | conflict |
| `challenge:cpsc_2018/g2/A1757` | 2 | `["cpsc_2018/g2/A1757", "cpsc_2018_extra/g4/Q3411"]` | conflict |
| `challenge:cpsc_2018/g5/A4123` | 2 | `["cpsc_2018/g5/A4123", "cpsc_2018_extra/g2/Q1858"]` | conflict |
| `challenge:cpsc_2018/g7/A6475` | 2 | `["cpsc_2018/g7/A6475", "cpsc_2018_extra/g2/Q1442"]` | conflict |
| `challenge:cpsc_2018/g5/A4049` | 2 | `["cpsc_2018/g5/A4049", "cpsc_2018_extra/g1/Q0087"]` | conflict |
| `challenge:cpsc_2018/g3/A2503` | 2 | `["cpsc_2018/g3/A2503", "cpsc_2018/g5/A4339"]` | agree |
| `challenge:cpsc_2018/g4/A3233` | 2 | `["cpsc_2018/g4/A3233", "cpsc_2018_extra/g1/Q0115"]` | conflict |
| `challenge:georgia/g1/E00940` | 2 | `["georgia/g1/E00940", "georgia/g1/E00949"]` | agree |
| `challenge:cpsc_2018/g7/A6087` | 2 | `["cpsc_2018/g7/A6087", "cpsc_2018/g7/A6127"]` | agree |
| `challenge:cpsc_2018/g5/A4578` | 2 | `["cpsc_2018/g5/A4578", "cpsc_2018/g6/A5413"]` | agree |
| `challenge:cpsc_2018/g1/A0182` | 2 | `["cpsc_2018/g1/A0182", "cpsc_2018/g3/A2553"]` | agree |
| `challenge:cpsc_2018/g7/A6676` | 2 | `["cpsc_2018/g7/A6676", "cpsc_2018_extra/g2/Q2055"]` | conflict |
| `challenge:cpsc_2018/g2/A1781` | 2 | `["cpsc_2018/g2/A1781", "cpsc_2018_extra/g1/Q0971"]` | conflict |
| `challenge:cpsc_2018/g1/A0464` | 2 | `["cpsc_2018/g1/A0464", "cpsc_2018/g3/A2232"]` | agree |
| `challenge:cpsc_2018/g3/A2214` | 2 | `["cpsc_2018/g3/A2214", "cpsc_2018/g3/A2878"]` | agree |
| `challenge:georgia/g9/E08759` | 2 | `["georgia/g9/E08759", "georgia/g9/E08839"]` | agree |
| `challenge:cpsc_2018_extra/g2/Q1619` | 2 | `["cpsc_2018_extra/g2/Q1619", "cpsc_2018_extra/g2/Q1752"]` | agree |
| `challenge:cpsc_2018/g2/A1406` | 2 | `["cpsc_2018/g2/A1406", "cpsc_2018_extra/g1/Q0671"]` | conflict |
| `challenge:cpsc_2018/g6/A5006` | 2 | `["cpsc_2018/g6/A5006", "cpsc_2018_extra/g3/Q2906"]` | conflict |
| `challenge:cpsc_2018/g3/A2520` | 2 | `["cpsc_2018/g3/A2520", "cpsc_2018/g6/A5795"]` | agree |
| `challenge:cpsc_2018/g2/A1521` | 2 | `["cpsc_2018/g2/A1521", "cpsc_2018_extra/g2/Q1146"]` | conflict |
| `challenge:cpsc_2018/g1/A0580` | 2 | `["cpsc_2018/g1/A0580", "cpsc_2018_extra/g2/Q1039"]` | conflict |
| `challenge:cpsc_2018/g2/A1040` | 2 | `["cpsc_2018/g2/A1040", "cpsc_2018_extra/g1/Q0859"]` | conflict |
| `challenge:cpsc_2018/g1/A0431` | 2 | `["cpsc_2018/g1/A0431", "cpsc_2018/g7/A6291"]` | agree |
| `challenge:georgia/g10/E09383` | 2 | `["georgia/g10/E09383", "georgia/g10/E09397"]` | agree |
| `challenge:cpsc_2018/g5/A4353` | 2 | `["cpsc_2018/g5/A4353", "cpsc_2018/g6/A5129"]` | agree |
| `challenge:cpsc_2018_extra/g3/Q2640` | 2 | `["cpsc_2018_extra/g3/Q2640", "cpsc_2018_extra/g3/Q2763"]` | agree |
| `challenge:cpsc_2018/g5/A4272` | 2 | `["cpsc_2018/g5/A4272", "cpsc_2018_extra/g2/Q1042"]` | conflict |
| `challenge:cpsc_2018/g5/A4233` | 2 | `["cpsc_2018/g5/A4233", "cpsc_2018_extra/g1/Q0483"]` | conflict |
| `challenge:cpsc_2018/g1/A0236` | 2 | `["cpsc_2018/g1/A0236", "cpsc_2018_extra/g2/Q2025"]` | conflict |
| `challenge:cpsc_2018/g1/A0506` | 2 | `["cpsc_2018/g1/A0506", "cpsc_2018_extra/g1/Q0130"]` | conflict |
| `challenge:cpsc_2018/g7/A6137` | 2 | `["cpsc_2018/g7/A6137", "cpsc_2018_extra/g4/Q3517"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0393` | 2 | `["cpsc_2018_extra/g1/Q0393", "cpsc_2018_extra/g1/Q0590"]` | conflict |
| `challenge:cpsc_2018/g5/A4243` | 2 | `["cpsc_2018/g5/A4243", "cpsc_2018_extra/g3/Q2674"]` | conflict |
| `challenge:cpsc_2018/g2/A1487` | 2 | `["cpsc_2018/g2/A1487", "cpsc_2018/g5/A4518"]` | agree |
| `challenge:georgia/g1/E00296` | 2 | `["georgia/g1/E00296", "georgia/g1/E00375"]` | agree |
| `challenge:cpsc_2018/g3/A2080` | 2 | `["cpsc_2018/g3/A2080", "cpsc_2018/g7/A6223"]` | agree |
| `challenge:georgia/g1/E00278` | 2 | `["georgia/g1/E00278", "georgia/g1/E00359"]` | agree |
| `challenge:georgia/g1/E00230` | 2 | `["georgia/g1/E00230", "georgia/g1/E00302"]` | agree |
| `challenge:cpsc_2018/g4/A3180` | 2 | `["cpsc_2018/g4/A3180", "cpsc_2018_extra/g4/Q3356"]` | conflict |
| `challenge:cpsc_2018/g1/A0055` | 2 | `["cpsc_2018/g1/A0055", "cpsc_2018_extra/g4/Q3343"]` | conflict |
| `challenge:cpsc_2018/g2/A1576` | 2 | `["cpsc_2018/g2/A1576", "cpsc_2018/g6/A5141"]` | agree |
| `challenge:cpsc_2018/g5/A4539` | 2 | `["cpsc_2018/g5/A4539", "cpsc_2018_extra/g2/Q1714"]` | conflict |
| `challenge:cpsc_2018/g5/A4680` | 2 | `["cpsc_2018/g5/A4680", "cpsc_2018_extra/g3/Q2481"]` | conflict |
| `challenge:cpsc_2018/g3/A2304` | 2 | `["cpsc_2018/g3/A2304", "cpsc_2018_extra/g2/Q1504"]` | conflict |
| `challenge:cpsc_2018/g4/A3389` | 2 | `["cpsc_2018/g4/A3389", "cpsc_2018/g7/A6408"]` | agree |
| `challenge:cpsc_2018/g2/A1434` | 2 | `["cpsc_2018/g2/A1434", "cpsc_2018/g6/A5683"]` | agree |
| `challenge:georgia/g9/E08722` | 2 | `["georgia/g9/E08722", "georgia/g9/E08808"]` | agree |
| `challenge:cpsc_2018/g1/A0247` | 2 | `["cpsc_2018/g1/A0247", "cpsc_2018_extra/g1/Q0218"]` | conflict |
| `challenge:georgia/g10/E09391` | 2 | `["georgia/g10/E09391", "georgia/g10/E09403"]` | agree |
| `challenge:cpsc_2018/g1/A0919` | 2 | `["cpsc_2018/g1/A0919", "cpsc_2018/g7/A6234"]` | agree |
| `challenge:cpsc_2018/g4/A3967` | 2 | `["cpsc_2018/g4/A3967", "cpsc_2018/g6/A5781"]` | agree |
| `challenge:cpsc_2018/g2/A1505` | 2 | `["cpsc_2018/g2/A1505", "cpsc_2018/g7/A6031"]` | agree |
| `challenge:cpsc_2018/g5/A4501` | 2 | `["cpsc_2018/g5/A4501", "cpsc_2018/g6/A5801"]` | agree |
| `challenge:cpsc_2018_extra/g3/Q2403` | 2 | `["cpsc_2018_extra/g3/Q2403", "cpsc_2018_extra/g3/Q2463"]` | agree |
| `challenge:cpsc_2018/g3/A2058` | 2 | `["cpsc_2018/g3/A2058", "cpsc_2018_extra/g2/Q1907"]` | conflict |
| `challenge:georgia/g1/E00366` | 2 | `["georgia/g1/E00366", "georgia/g1/E00367"]` | agree |
| `challenge:georgia/g1/E00503` | 2 | `["georgia/g1/E00503", "georgia/g1/E00517"]` | agree |
| `challenge:georgia/g8/E07394` | 2 | `["georgia/g8/E07394", "georgia/g8/E07395"]` | agree |
| `challenge:cpsc_2018/g3/A2013` | 2 | `["cpsc_2018/g3/A2013", "cpsc_2018/g7/A6674"]` | agree |
| `challenge:cpsc_2018/g1/A0224` | 2 | `["cpsc_2018/g1/A0224", "cpsc_2018/g3/A2069"]` | agree |
| `challenge:cpsc_2018/g5/A4499` | 2 | `["cpsc_2018/g5/A4499", "cpsc_2018/g6/A5488"]` | agree |
| `challenge:cpsc_2018/g6/A5626` | 2 | `["cpsc_2018/g6/A5626", "cpsc_2018_extra/g1/Q0704"]` | conflict |
| `challenge:cpsc_2018/g4/A3618` | 2 | `["cpsc_2018/g4/A3618", "cpsc_2018/g4/A3895"]` | agree |
| `challenge:cpsc_2018/g3/A2004` | 2 | `["cpsc_2018/g3/A2004", "cpsc_2018_extra/g4/Q3123"]` | agree |
| `challenge:cpsc_2018/g5/A4879` | 2 | `["cpsc_2018/g5/A4879", "cpsc_2018/g6/A5304"]` | agree |
| `challenge:georgia/g1/E00499` | 2 | `["georgia/g1/E00499", "georgia/g1/E00513"]` | agree |
| `challenge:cpsc_2018/g5/A4028` | 2 | `["cpsc_2018/g5/A4028", "cpsc_2018/g6/A5445"]` | agree |
| `challenge:georgia/g7/E06902` | 2 | `["georgia/g7/E06902", "georgia/g7/E06921"]` | agree |
| `challenge:cpsc_2018/g4/A3951` | 2 | `["cpsc_2018/g4/A3951", "cpsc_2018_extra/g2/Q1197"]` | conflict |
| `challenge:cpsc_2018/g1/A0178` | 2 | `["cpsc_2018/g1/A0178", "cpsc_2018_extra/g1/Q0948"]` | conflict |
| `challenge:cpsc_2018/g2/A1378` | 2 | `["cpsc_2018/g2/A1378", "cpsc_2018/g4/A3760"]` | agree |
| `challenge:cpsc_2018/g1/A0251` | 2 | `["cpsc_2018/g1/A0251", "cpsc_2018/g5/A4648"]` | agree |
| `challenge:cpsc_2018/g3/A2952` | 2 | `["cpsc_2018/g3/A2952", "cpsc_2018_extra/g1/Q0214"]` | conflict |
| `challenge:cpsc_2018/g1/A0641` | 2 | `["cpsc_2018/g1/A0641", "cpsc_2018_extra/g2/Q1275"]` | conflict |
| `challenge:georgia/g1/E00255` | 2 | `["georgia/g1/E00255", "georgia/g1/E00332"]` | agree |
| `challenge:cpsc_2018/g3/A2100` | 2 | `["cpsc_2018/g3/A2100", "cpsc_2018/g3/A2898"]` | agree |
| `challenge:cpsc_2018/g5/A4915` | 2 | `["cpsc_2018/g5/A4915", "cpsc_2018/g6/A5658"]` | agree |
| `challenge:cpsc_2018/g6/A5434` | 2 | `["cpsc_2018/g6/A5434", "cpsc_2018_extra/g3/Q2077"]` | agree |
| `challenge:cpsc_2018/g3/A2526` | 2 | `["cpsc_2018/g3/A2526", "cpsc_2018_extra/g1/Q0040"]` | conflict |
| `challenge:cpsc_2018/g6/A5321` | 2 | `["cpsc_2018/g6/A5321", "cpsc_2018_extra/g1/Q0575"]` | conflict |
| `challenge:cpsc_2018/g3/A2872` | 2 | `["cpsc_2018/g3/A2872", "cpsc_2018/g4/A3299"]` | agree |
| `challenge:cpsc_2018/g5/A4431` | 2 | `["cpsc_2018/g5/A4431", "cpsc_2018_extra/g2/Q1171"]` | conflict |
| `challenge:cpsc_2018/g2/A1795` | 2 | `["cpsc_2018/g2/A1795", "cpsc_2018_extra/g1/Q0412"]` | conflict |
| `challenge:cpsc_2018/g3/A2430` | 2 | `["cpsc_2018/g3/A2430", "cpsc_2018/g4/A3330"]` | agree |
| `challenge:cpsc_2018/g2/A1064` | 2 | `["cpsc_2018/g2/A1064", "cpsc_2018_extra/g2/Q1945"]` | conflict |
| `challenge:cpsc_2018/g1/A0308` | 2 | `["cpsc_2018/g1/A0308", "cpsc_2018/g1/A0658"]` | agree |
| `challenge:cpsc_2018/g2/A1391` | 2 | `["cpsc_2018/g2/A1391", "cpsc_2018_extra/g1/Q0388"]` | conflict |
| `challenge:cpsc_2018/g2/A1897` | 2 | `["cpsc_2018/g2/A1897", "cpsc_2018/g6/A5554"]` | agree |
| `challenge:cpsc_2018/g6/A5938` | 2 | `["cpsc_2018/g6/A5938", "cpsc_2018_extra/g1/Q0406"]` | conflict |
| `challenge:cpsc_2018/g1/A0652` | 2 | `["cpsc_2018/g1/A0652", "cpsc_2018_extra/g3/Q2555"]` | conflict |
| `challenge:cpsc_2018/g3/A2011` | 2 | `["cpsc_2018/g3/A2011", "cpsc_2018/g6/A5093"]` | agree |
| `challenge:georgia/g1/E00290` | 2 | `["georgia/g1/E00290", "georgia/g1/E00369"]` | agree |
| `challenge:cpsc_2018/g4/A3761` | 2 | `["cpsc_2018/g4/A3761", "cpsc_2018/g6/A5145"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0237` | 2 | `["cpsc_2018_extra/g1/Q0237", "cpsc_2018_extra/g2/Q1648"]` | conflict |
| `challenge:cpsc_2018/g2/A1044` | 2 | `["cpsc_2018/g2/A1044", "cpsc_2018/g3/A2106"]` | agree |
| `challenge:cpsc_2018/g5/A4599` | 2 | `["cpsc_2018/g5/A4599", "cpsc_2018_extra/g1/Q0074"]` | conflict |
| `challenge:cpsc_2018/g6/A5705` | 2 | `["cpsc_2018/g6/A5705", "cpsc_2018_extra/g1/Q0293"]` | conflict |
| `challenge:cpsc_2018/g2/A1654` | 2 | `["cpsc_2018/g2/A1654", "cpsc_2018/g4/A3681"]` | agree |
| `challenge:cpsc_2018/g5/A4559` | 2 | `["cpsc_2018/g5/A4559", "cpsc_2018_extra/g2/Q1622"]` | conflict |
| `challenge:cpsc_2018/g3/A2849` | 2 | `["cpsc_2018/g3/A2849", "cpsc_2018_extra/g2/Q1371"]` | conflict |
| `challenge:cpsc_2018/g1/A0237` | 2 | `["cpsc_2018/g1/A0237", "cpsc_2018/g5/A4271"]` | agree |
| `challenge:cpsc_2018/g4/A3146` | 2 | `["cpsc_2018/g4/A3146", "cpsc_2018_extra/g1/Q0513"]` | conflict |
| `challenge:cpsc_2018/g5/A4948` | 2 | `["cpsc_2018/g5/A4948", "cpsc_2018_extra/g2/Q1126"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1478` | 2 | `["cpsc_2018_extra/g2/Q1478", "cpsc_2018_extra/g4/Q3185"]` | agree |
| `challenge:cpsc_2018/g2/A1923` | 2 | `["cpsc_2018/g2/A1923", "cpsc_2018_extra/g1/Q0023"]` | conflict |
| `challenge:cpsc_2018/g2/A1260` | 2 | `["cpsc_2018/g2/A1260", "cpsc_2018_extra/g1/Q0374"]` | conflict |
| `challenge:cpsc_2018/g1/A0932` | 2 | `["cpsc_2018/g1/A0932", "cpsc_2018/g2/A1592"]` | agree |
| `challenge:cpsc_2018/g3/A2114` | 2 | `["cpsc_2018/g3/A2114", "cpsc_2018/g6/A5969"]` | agree |
| `challenge:georgia/g10/E09379` | 2 | `["georgia/g10/E09379", "georgia/g10/E09400"]` | agree |
| `challenge:cpsc_2018/g4/A3911` | 2 | `["cpsc_2018/g4/A3911", "cpsc_2018/g6/A5100"]` | agree |
| `challenge:georgia/g1/E00251` | 2 | `["georgia/g1/E00251", "georgia/g1/E00326"]` | agree |
| `challenge:georgia/g1/E00434` | 2 | `["georgia/g1/E00434", "georgia/g1/E00435"]` | agree |
| `challenge:cpsc_2018/g1/A0503` | 2 | `["cpsc_2018/g1/A0503", "cpsc_2018/g1/A0833"]` | agree |
| `challenge:cpsc_2018/g7/A6192` | 2 | `["cpsc_2018/g7/A6192", "cpsc_2018_extra/g3/Q2850"]` | agree |
| `challenge:cpsc_2018/g7/A6373` | 2 | `["cpsc_2018/g7/A6373", "cpsc_2018_extra/g1/Q0591"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0398` | 2 | `["cpsc_2018_extra/g1/Q0398", "cpsc_2018_extra/g4/Q3404"]` | conflict |
| `challenge:cpsc_2018/g5/A4472` | 2 | `["cpsc_2018/g5/A4472", "cpsc_2018_extra/g4/Q3168"]` | conflict |
| `challenge:cpsc_2018/g2/A1871` | 2 | `["cpsc_2018/g2/A1871", "cpsc_2018/g4/A3324"]` | agree |
| `challenge:cpsc_2018/g2/A1740` | 2 | `["cpsc_2018/g2/A1740", "cpsc_2018/g5/A4998"]` | agree |
| `challenge:cpsc_2018/g1/A0043` | 2 | `["cpsc_2018/g1/A0043", "cpsc_2018/g1/A0695"]` | agree |
| `challenge:georgia/g10/E09985` | 2 | `["georgia/g10/E09985", "georgia/g10/E09996"]` | agree |
| `challenge:cpsc_2018/g3/A2625` | 3 | `["cpsc_2018/g3/A2625", "cpsc_2018/g4/A3065", "cpsc_2018_extra/g2/Q1117"]` | conflict |
| `challenge:cpsc_2018/g3/A2158` | 2 | `["cpsc_2018/g3/A2158", "cpsc_2018/g7/A6382"]` | agree |
| `challenge:cpsc_2018/g4/A3609` | 2 | `["cpsc_2018/g4/A3609", "cpsc_2018_extra/g4/Q3438"]` | agree |
| `challenge:cpsc_2018/g2/A1937` | 2 | `["cpsc_2018/g2/A1937", "cpsc_2018/g3/A2175"]` | agree |
| `challenge:cpsc_2018/g2/A1497` | 2 | `["cpsc_2018/g2/A1497", "cpsc_2018/g2/A1727"]` | agree |
| `challenge:cpsc_2018_extra/g3/Q2426` | 2 | `["cpsc_2018_extra/g3/Q2426", "cpsc_2018_extra/g4/Q3437"]` | conflict |
| `challenge:cpsc_2018/g2/A1392` | 2 | `["cpsc_2018/g2/A1392", "cpsc_2018_extra/g2/Q1270"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0132` | 2 | `["cpsc_2018_extra/g1/Q0132", "cpsc_2018_extra/g3/Q2728"]` | agree |
| `challenge:cpsc_2018/g3/A2339` | 2 | `["cpsc_2018/g3/A2339", "cpsc_2018/g5/A4993"]` | agree |
| `challenge:cpsc_2018/g2/A1236` | 4 | `["cpsc_2018/g2/A1236", "cpsc_2018/g2/A1666", "cpsc_2018/g4/A3595", "cpsc_2018_extra/g2/Q1489"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0153` | 2 | `["cpsc_2018_extra/g1/Q0153", "cpsc_2018_extra/g2/Q1563"]` | conflict |
| `challenge:cpsc_2018/g3/A2096` | 2 | `["cpsc_2018/g3/A2096", "cpsc_2018/g3/A2374"]` | agree |
| `challenge:cpsc_2018/g2/A1794` | 2 | `["cpsc_2018/g2/A1794", "cpsc_2018/g6/A5810"]` | agree |
| `challenge:cpsc_2018/g3/A2386` | 2 | `["cpsc_2018/g3/A2386", "cpsc_2018_extra/g1/Q0500"]` | conflict |
| `challenge:cpsc_2018/g2/A1427` | 2 | `["cpsc_2018/g2/A1427", "cpsc_2018_extra/g4/Q3195"]` | conflict |
| `challenge:cpsc_2018/g2/A1917` | 2 | `["cpsc_2018/g2/A1917", "cpsc_2018_extra/g2/Q1477"]` | conflict |
| `challenge:cpsc_2018_extra/g2/Q1200` | 2 | `["cpsc_2018_extra/g2/Q1200", "cpsc_2018_extra/g2/Q1506"]` | agree |
| `challenge:georgia/g1/E00263` | 2 | `["georgia/g1/E00263", "georgia/g1/E00344"]` | agree |
| `challenge:cpsc_2018/g6/A5734` | 2 | `["cpsc_2018/g6/A5734", "cpsc_2018_extra/g1/Q0134"]` | conflict |
| `challenge:cpsc_2018/g4/A3209` | 2 | `["cpsc_2018/g4/A3209", "cpsc_2018/g6/A5576"]` | agree |
| `challenge:georgia/g1/E00847` | 2 | `["georgia/g1/E00847", "georgia/g1/E00859"]` | agree |
| `challenge:cpsc_2018/g4/A3955` | 3 | `["cpsc_2018/g4/A3955", "cpsc_2018/g5/A4991", "cpsc_2018_extra/g4/Q3117"]` | conflict |
| `challenge:georgia/g11/E10013` | 2 | `["georgia/g11/E10013", "georgia/g11/E10032"]` | agree |
| `challenge:cpsc_2018/g4/A3230` | 2 | `["cpsc_2018/g4/A3230", "cpsc_2018_extra/g4/Q3355"]` | conflict |
| `challenge:cpsc_2018/g6/A5668` | 2 | `["cpsc_2018/g6/A5668", "cpsc_2018_extra/g2/Q1532"]` | conflict |
| `challenge:cpsc_2018/g1/A0607` | 2 | `["cpsc_2018/g1/A0607", "cpsc_2018/g6/A5627"]` | agree |
| `challenge:cpsc_2018_extra/g1/Q0310` | 2 | `["cpsc_2018_extra/g1/Q0310", "cpsc_2018_extra/g1/Q0578"]` | conflict |
| `challenge:cpsc_2018/g1/A0213` | 2 | `["cpsc_2018/g1/A0213", "cpsc_2018/g6/A5589"]` | agree |
| `challenge:cpsc_2018/g5/A4525` | 2 | `["cpsc_2018/g5/A4525", "cpsc_2018_extra/g1/Q0973"]` | conflict |
| `challenge:cpsc_2018/g3/A2853` | 2 | `["cpsc_2018/g3/A2853", "cpsc_2018_extra/g2/Q1482"]` | conflict |
| `challenge:cpsc_2018/g7/A6150` | 2 | `["cpsc_2018/g7/A6150", "cpsc_2018_extra/g4/Q3405"]` | conflict |
| `challenge:cpsc_2018/g3/A2984` | 2 | `["cpsc_2018/g3/A2984", "cpsc_2018_extra/g2/Q1827"]` | conflict |
| `challenge:cpsc_2018/g7/A6171` | 2 | `["cpsc_2018/g7/A6171", "cpsc_2018_extra/g1/Q0778"]` | conflict |
| `challenge:cpsc_2018/g6/A5653` | 2 | `["cpsc_2018/g6/A5653", "cpsc_2018_extra/g3/Q2384"]` | conflict |
| `challenge:cpsc_2018/g2/A1171` | 2 | `["cpsc_2018/g2/A1171", "cpsc_2018/g2/A1527"]` | agree |
| `challenge:cpsc_2018/g4/A3104` | 2 | `["cpsc_2018/g4/A3104", "cpsc_2018_extra/g1/Q0309"]` | conflict |
| `challenge:cpsc_2018/g5/A4324` | 2 | `["cpsc_2018/g5/A4324", "cpsc_2018_extra/g3/Q2256"]` | conflict |
| `challenge:cpsc_2018/g2/A1962` | 2 | `["cpsc_2018/g2/A1962", "cpsc_2018/g6/A5370"]` | agree |
| `challenge:cpsc_2018/g6/A5352` | 2 | `["cpsc_2018/g6/A5352", "cpsc_2018_extra/g2/Q1232"]` | conflict |
| `challenge:cpsc_2018/g1/A0879` | 2 | `["cpsc_2018/g1/A0879", "cpsc_2018_extra/g2/Q1507"]` | conflict |
| `challenge:cpsc_2018/g1/A0787` | 2 | `["cpsc_2018/g1/A0787", "cpsc_2018_extra/g3/Q2835"]` | conflict |
| `challenge:cpsc_2018/g5/A4928` | 2 | `["cpsc_2018/g5/A4928", "cpsc_2018_extra/g1/Q0173"]` | conflict |
| `challenge:cpsc_2018/g1/A0835` | 2 | `["cpsc_2018/g1/A0835", "cpsc_2018/g7/A6296"]` | agree |
| `challenge:cpsc_2018/g2/A1002` | 2 | `["cpsc_2018/g2/A1002", "cpsc_2018_extra/g4/Q3446"]` | conflict |
| `challenge:cpsc_2018/g1/A0959` | 2 | `["cpsc_2018/g1/A0959", "cpsc_2018_extra/g3/Q2346"]` | conflict |
| `challenge:cpsc_2018/g1/A0300` | 2 | `["cpsc_2018/g1/A0300", "cpsc_2018/g3/A2572"]` | agree |
| `challenge:cpsc_2018/g2/A1960` | 2 | `["cpsc_2018/g2/A1960", "cpsc_2018_extra/g1/Q0466"]` | agree |
| `challenge:cpsc_2018/g4/A3026` | 2 | `["cpsc_2018/g4/A3026", "cpsc_2018/g5/A4142"]` | agree |
| `challenge:cpsc_2018/g3/A2439` | 2 | `["cpsc_2018/g3/A2439", "cpsc_2018_extra/g1/Q0225"]` | conflict |
| `challenge:cpsc_2018/g7/A6803` | 2 | `["cpsc_2018/g7/A6803", "cpsc_2018_extra/g1/Q0946"]` | conflict |
| `challenge:georgia/g1/E00252` | 2 | `["georgia/g1/E00252", "georgia/g1/E00327"]` | agree |
| `challenge:cpsc_2018/g3/A2795` | 2 | `["cpsc_2018/g3/A2795", "cpsc_2018/g7/A6328"]` | agree |
| `challenge:cpsc_2018/g3/A2465` | 2 | `["cpsc_2018/g3/A2465", "cpsc_2018_extra/g4/Q3388"]` | agree |
| `challenge:cpsc_2018/g7/A6482` | 2 | `["cpsc_2018/g7/A6482", "cpsc_2018_extra/g3/Q2586"]` | conflict |
| `challenge:cpsc_2018/g4/A3460` | 2 | `["cpsc_2018/g4/A3460", "cpsc_2018/g5/A4112"]` | agree |
| `challenge:cpsc_2018/g5/A4292` | 2 | `["cpsc_2018/g5/A4292", "cpsc_2018/g6/A5715"]` | agree |
| `challenge:georgia/g10/E09382` | 2 | `["georgia/g10/E09382", "georgia/g10/E09394"]` | agree |
| `challenge:georgia/g9/E08750` | 2 | `["georgia/g9/E08750", "georgia/g9/E08832"]` | agree |
| `challenge:cpsc_2018/g3/A2593` | 2 | `["cpsc_2018/g3/A2593", "cpsc_2018_extra/g2/Q2045"]` | conflict |
| `challenge:cpsc_2018/g6/A5867` | 2 | `["cpsc_2018/g6/A5867", "cpsc_2018_extra/g3/Q2302"]` | conflict |
| `challenge:cpsc_2018/g6/A5909` | 2 | `["cpsc_2018/g6/A5909", "cpsc_2018_extra/g2/Q1304"]` | conflict |
| `challenge:cpsc_2018/g5/A4344` | 2 | `["cpsc_2018/g5/A4344", "cpsc_2018/g6/A5085"]` | agree |
| `challenge:cpsc_2018/g1/A0384` | 2 | `["cpsc_2018/g1/A0384", "cpsc_2018/g7/A6327"]` | agree |
| `challenge:cpsc_2018/g4/A3391` | 2 | `["cpsc_2018/g4/A3391", "cpsc_2018/g6/A5724"]` | agree |
| `challenge:cpsc_2018/g4/A3605` | 2 | `["cpsc_2018/g4/A3605", "cpsc_2018_extra/g3/Q2716"]` | conflict |
| `challenge:georgia/g1/E00279` | 2 | `["georgia/g1/E00279", "georgia/g1/E00360"]` | agree |
| `challenge:cpsc_2018/g4/A3702` | 2 | `["cpsc_2018/g4/A3702", "cpsc_2018_extra/g3/Q2962"]` | conflict |
| `challenge:cpsc_2018/g3/A2047` | 2 | `["cpsc_2018/g3/A2047", "cpsc_2018_extra/g2/Q1288"]` | conflict |
| `challenge:cpsc_2018/g5/A4006` | 2 | `["cpsc_2018/g5/A4006", "cpsc_2018_extra/g2/Q1670"]` | conflict |
| `challenge:cpsc_2018/g5/A4898` | 2 | `["cpsc_2018/g5/A4898", "cpsc_2018/g6/A5095"]` | agree |
| `challenge:cpsc_2018/g5/A4359` | 2 | `["cpsc_2018/g5/A4359", "cpsc_2018/g7/A6219"]` | agree |
| `challenge:cpsc_2018/g3/A2084` | 2 | `["cpsc_2018/g3/A2084", "cpsc_2018_extra/g2/Q1434"]` | conflict |
| `challenge:cpsc_2018/g1/A0910` | 2 | `["cpsc_2018/g1/A0910", "cpsc_2018/g6/A5517"]` | agree |
| `challenge:cpsc_2018/g6/A5549` | 2 | `["cpsc_2018/g6/A5549", "cpsc_2018_extra/g2/Q1481"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0805` | 2 | `["cpsc_2018_extra/g1/Q0805", "cpsc_2018_extra/g3/Q2635"]` | conflict |
| `challenge:cpsc_2018/g1/A0782` | 2 | `["cpsc_2018/g1/A0782", "cpsc_2018/g7/A6116"]` | agree |
| `challenge:cpsc_2018/g1/A0643` | 2 | `["cpsc_2018/g1/A0643", "cpsc_2018/g2/A1890"]` | agree |
| `challenge:cpsc_2018/g3/A2852` | 2 | `["cpsc_2018/g3/A2852", "cpsc_2018_extra/g4/Q3161"]` | conflict |
| `challenge:cpsc_2018/g1/A0417` | 2 | `["cpsc_2018/g1/A0417", "cpsc_2018_extra/g1/Q0666"]` | conflict |
| `challenge:cpsc_2018/g3/A2265` | 2 | `["cpsc_2018/g3/A2265", "cpsc_2018/g5/A4673"]` | agree |
| `challenge:cpsc_2018/g3/A2708` | 2 | `["cpsc_2018/g3/A2708", "cpsc_2018_extra/g3/Q2543"]` | conflict |
| `challenge:cpsc_2018/g4/A3401` | 2 | `["cpsc_2018/g4/A3401", "cpsc_2018_extra/g2/Q1110"]` | conflict |
| `challenge:cpsc_2018/g1/A0204` | 2 | `["cpsc_2018/g1/A0204", "cpsc_2018_extra/g2/Q1464"]` | conflict |
| `challenge:cpsc_2018/g1/A0886` | 2 | `["cpsc_2018/g1/A0886", "cpsc_2018_extra/g3/Q2682"]` | conflict |
| `challenge:cpsc_2018/g3/A2470` | 2 | `["cpsc_2018/g3/A2470", "cpsc_2018_extra/g3/Q2574"]` | conflict |
| `challenge:cpsc_2018/g4/A3334` | 2 | `["cpsc_2018/g4/A3334", "cpsc_2018_extra/g3/Q2397"]` | conflict |
| `challenge:cpsc_2018/g3/A2967` | 2 | `["cpsc_2018/g3/A2967", "cpsc_2018_extra/g2/Q1920"]` | conflict |
| `challenge:cpsc_2018_extra/g4/Q3169` | 2 | `["cpsc_2018_extra/g4/Q3169", "cpsc_2018_extra/g4/Q3240"]` | conflict |
| `challenge:cpsc_2018/g7/A6867` | 2 | `["cpsc_2018/g7/A6867", "cpsc_2018_extra/g1/Q0195"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0366` | 2 | `["cpsc_2018_extra/g1/Q0366", "cpsc_2018_extra/g3/Q2550"]` | agree |
| `challenge:cpsc_2018/g6/A5396` | 2 | `["cpsc_2018/g6/A5396", "cpsc_2018_extra/g1/Q0411"]` | conflict |
| `challenge:cpsc_2018/g1/A0692` | 2 | `["cpsc_2018/g1/A0692", "cpsc_2018/g7/A6834"]` | agree |
| `challenge:georgia/g9/E08739` | 2 | `["georgia/g9/E08739", "georgia/g9/E08781"]` | agree |
| `challenge:cpsc_2018/g4/A3072` | 2 | `["cpsc_2018/g4/A3072", "cpsc_2018/g7/A6232"]` | agree |
| `challenge:cpsc_2018/g3/A2135` | 2 | `["cpsc_2018/g3/A2135", "cpsc_2018_extra/g4/Q3561"]` | conflict |
| `challenge:cpsc_2018_extra/g1/Q0303` | 2 | `["cpsc_2018_extra/g1/Q0303", "cpsc_2018_extra/g1/Q0504"]` | agree |
| `challenge:cpsc_2018/g6/A5029` | 2 | `["cpsc_2018/g6/A5029", "cpsc_2018/g7/A6211"]` | agree |
| `challenge:cpsc_2018/g1/A0414` | 2 | `["cpsc_2018/g1/A0414", "cpsc_2018/g6/A5684"]` | agree |
| `challenge:cpsc_2018/g6/A5595` | 2 | `["cpsc_2018/g6/A5595", "cpsc_2018_extra/g2/Q1785"]` | conflict |
| `challenge:cpsc_2018/g1/A0385` | 3 | `["cpsc_2018/g1/A0385", "cpsc_2018/g6/A5643", "cpsc_2018_extra/g2/Q1305"]` | conflict |
| `challenge:georgia/g1/E00272` | 2 | `["georgia/g1/E00272", "georgia/g1/E00356"]` | agree |
| `challenge:cpsc_2018/g2/A1156` | 2 | `["cpsc_2018/g2/A1156", "cpsc_2018_extra/g4/Q3263"]` | conflict |
| `challenge:cpsc_2018/g7/A6540` | 2 | `["cpsc_2018/g7/A6540", "cpsc_2018_extra/g3/Q2611"]` | conflict |
| `challenge:georgia/g1/E00264` | 2 | `["georgia/g1/E00264", "georgia/g1/E00347"]` | agree |
| `challenge:cpsc_2018/g1/A0428` | 3 | `["cpsc_2018/g1/A0428", "cpsc_2018_extra/g1/Q0660", "cpsc_2018_extra/g1/Q0673"]` | conflict |
| `challenge:cpsc_2018/g4/A3966` | 2 | `["cpsc_2018/g4/A3966", "cpsc_2018_extra/g3/Q2524"]` | conflict |
| `challenge:cpsc_2018/g1/A0557` | 2 | `["cpsc_2018/g1/A0557", "cpsc_2018/g5/A4356"]` | agree |
| `challenge:georgia/g10/E09982` | 2 | `["georgia/g10/E09982", "georgia/g10/E09994"]` | agree |
| `challenge:georgia/g10/E09389` | 2 | `["georgia/g10/E09389", "georgia/g10/E09402"]` | agree |
| `challenge:cpsc_2018/g2/A1325` | 2 | `["cpsc_2018/g2/A1325", "cpsc_2018_extra/g3/Q2813"]` | conflict |
| `challenge:cpsc_2018/g3/A2330` | 2 | `["cpsc_2018/g3/A2330", "cpsc_2018/g6/A5760"]` | agree |
| `challenge:cpsc_2018/g5/A4102` | 2 | `["cpsc_2018/g5/A4102", "cpsc_2018/g5/A4881"]` | agree |
| `challenge:cpsc_2018/g3/A2989` | 2 | `["cpsc_2018/g3/A2989", "cpsc_2018_extra/g4/Q3255"]` | conflict |
| `challenge:cpsc_2018/g5/A4716` | 2 | `["cpsc_2018/g5/A4716", "cpsc_2018/g7/A6218"]` | agree |
| `challenge:cpsc_2018/g3/A2654` | 2 | `["cpsc_2018/g3/A2654", "cpsc_2018/g5/A4075"]` | agree |
| `challenge:georgia/g1/E00271` | 2 | `["georgia/g1/E00271", "georgia/g1/E00355"]` | agree |

## 5. Annotation conflicts

Unresolved groups: **357**

| Canonical | Records | Annotations | Resolution |
|---|---|---|---|
| `challenge:cpsc_2018/g2/A1417` | `["cpsc_2018/g2/A1417", "cpsc_2018_extra/g3/Q2719"]` | `{"cpsc_2018/g2/A1417": ["429622005"], "cpsc_2018_extra/g3/Q2719": ["164867002", "446813000", "429622005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3437` | `["cpsc_2018/g4/A3437", "cpsc_2018_extra/g3/Q2175"]` | `{"cpsc_2018/g4/A3437": ["164889003"], "cpsc_2018_extra/g3/Q2175": ["54329005", "164865005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5641` | `["cpsc_2018/g6/A5641", "cpsc_2018_extra/g3/Q2554"]` | `{"cpsc_2018/g6/A5641": ["164931005"], "cpsc_2018_extra/g3/Q2554": ["54329005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2198` | `["cpsc_2018/g3/A2198", "cpsc_2018_extra/g1/Q0577"]` | `{"cpsc_2018/g3/A2198": ["164931005"], "cpsc_2018_extra/g1/Q0577": ["164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0010` | `["cpsc_2018/g1/A0010", "cpsc_2018_extra/g4/Q3553"]` | `{"cpsc_2018/g1/A0010": ["59118001"], "cpsc_2018_extra/g4/Q3553": ["713426002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3075` | `["cpsc_2018/g4/A3075", "cpsc_2018_extra/g2/Q1351"]` | `{"cpsc_2018/g4/A3075": ["164889003"], "cpsc_2018_extra/g2/Q1351": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6345` | `["cpsc_2018/g7/A6345", "cpsc_2018_extra/g3/Q3096"]` | `{"cpsc_2018/g7/A6345": ["164884008"], "cpsc_2018_extra/g3/Q3096": ["63593006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3734` | `["cpsc_2018/g4/A3734", "cpsc_2018_extra/g3/Q2880"]` | `{"cpsc_2018/g4/A3734": ["164889003"], "cpsc_2018_extra/g3/Q2880": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0700` | `["cpsc_2018/g1/A0700", "cpsc_2018_extra/g3/Q2138"]` | `{"cpsc_2018/g1/A0700": ["164889003"], "cpsc_2018_extra/g3/Q2138": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3701` | `["cpsc_2018/g4/A3701", "cpsc_2018_extra/g3/Q2899"]` | `{"cpsc_2018/g4/A3701": ["164889003"], "cpsc_2018_extra/g3/Q2899": ["164867002", "164889003", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3074` | `["cpsc_2018/g4/A3074", "cpsc_2018_extra/g3/Q2278"]` | `{"cpsc_2018/g4/A3074": ["429622005"], "cpsc_2018_extra/g3/Q2278": ["164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3910` | `["cpsc_2018/g4/A3910", "cpsc_2018_extra/g3/Q2529"]` | `{"cpsc_2018/g4/A3910": ["270492004"], "cpsc_2018_extra/g3/Q2529": ["270492004", "427172004", "698252002", "164873001", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6554` | `["cpsc_2018/g7/A6554", "cpsc_2018_extra/g2/Q1901"]` | `{"cpsc_2018/g7/A6554": ["164884008"], "cpsc_2018_extra/g2/Q1901": ["427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1944` | `["cpsc_2018/g2/A1944", "cpsc_2018_extra/g3/Q3088"]` | `{"cpsc_2018/g2/A1944": ["284470004"], "cpsc_2018_extra/g3/Q3088": ["284470004", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2367` | `["cpsc_2018/g3/A2367", "cpsc_2018_extra/g1/Q0787"]` | `{"cpsc_2018/g3/A2367": ["429622005"], "cpsc_2018_extra/g1/Q0787": ["164867002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0245` | `["cpsc_2018/g1/A0245", "cpsc_2018_extra/g4/Q3145"]` | `{"cpsc_2018/g1/A0245": ["164884008"], "cpsc_2018_extra/g4/Q3145": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5611` | `["cpsc_2018/g6/A5611", "cpsc_2018_extra/g4/Q3512"]` | `{"cpsc_2018/g6/A5611": ["270492004"], "cpsc_2018_extra/g4/Q3512": ["270492004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4718` | `["cpsc_2018/g5/A4718", "cpsc_2018_extra/g1/Q0579"]` | `{"cpsc_2018/g5/A4718": ["164889003"], "cpsc_2018_extra/g1/Q0579": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1048` | `["cpsc_2018/g2/A1048", "cpsc_2018_extra/g2/Q1082"]` | `{"cpsc_2018/g2/A1048": ["270492004"], "cpsc_2018_extra/g2/Q1082": ["270492004", "54329005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0147` | `["cpsc_2018/g1/A0147", "cpsc_2018_extra/g2/Q1821"]` | `{"cpsc_2018/g1/A0147": ["164931005"], "cpsc_2018_extra/g2/Q1821": ["428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3183` | `["cpsc_2018/g4/A3183", "cpsc_2018_extra/g1/Q0549"]` | `{"cpsc_2018/g4/A3183": ["164889003"], "cpsc_2018_extra/g1/Q0549": ["164889003", "29320008", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4348` | `["cpsc_2018/g5/A4348", "cpsc_2018_extra/g2/Q1250"]` | `{"cpsc_2018/g5/A4348": ["429622005"], "cpsc_2018_extra/g2/Q1250": ["429622005", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2315` | `["cpsc_2018/g3/A2315", "cpsc_2018_extra/g1/Q0049"]` | `{"cpsc_2018/g3/A2315": ["164909002"], "cpsc_2018_extra/g1/Q0049": ["251120003", "164867002", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1098` | `["cpsc_2018/g2/A1098", "cpsc_2018_extra/g1/Q0437"]` | `{"cpsc_2018/g2/A1098": ["164889003"], "cpsc_2018_extra/g1/Q0437": ["164873001", "195080001", "29320008", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g3/Q2717` | `["cpsc_2018_extra/g3/Q2717", "cpsc_2018_extra/g3/Q2811"]` | `{"cpsc_2018_extra/g3/Q2717": ["713426002", "713427006", "164867002", "428750005", "426627000"], "cpsc_2018_extra/g3/Q2811": ["713426002", "164867002", "428750005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1086` | `["cpsc_2018/g2/A1086", "cpsc_2018_extra/g2/Q1530"]` | `{"cpsc_2018/g2/A1086": ["164884008"], "cpsc_2018_extra/g2/Q1530": ["427172004"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4018` | `["cpsc_2018/g5/A4018", "cpsc_2018_extra/g3/Q2434"]` | `{"cpsc_2018/g5/A4018": ["164884008"], "cpsc_2018_extra/g3/Q2434": ["427172004", "164867002", "164861001", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1854` | `["cpsc_2018/g2/A1854", "cpsc_2018_extra/g1/Q0145"]` | `{"cpsc_2018/g2/A1854": ["164884008"], "cpsc_2018_extra/g1/Q0145": ["427172004", "413844008", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3551` | `["cpsc_2018/g4/A3551", "cpsc_2018_extra/g3/Q2957"]` | `{"cpsc_2018/g4/A3551": ["164931005"], "cpsc_2018_extra/g3/Q2957": ["54329005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5462` | `["cpsc_2018/g6/A5462", "cpsc_2018_extra/g2/Q1637"]` | `{"cpsc_2018/g6/A5462": ["164931005"], "cpsc_2018_extra/g2/Q1637": ["428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1123` | `["cpsc_2018/g2/A1123", "cpsc_2018_extra/g2/Q1354"]` | `{"cpsc_2018/g2/A1123": ["164931005"], "cpsc_2018_extra/g2/Q1354": ["164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0922` | `["cpsc_2018/g1/A0922", "cpsc_2018_extra/g1/Q0978"]` | `{"cpsc_2018/g1/A0922": ["164884008"], "cpsc_2018_extra/g1/Q0978": ["284470004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3524` | `["cpsc_2018/g4/A3524", "cpsc_2018_extra/g3/Q2772"]` | `{"cpsc_2018/g4/A3524": ["429622005"], "cpsc_2018_extra/g3/Q2772": ["429622005", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4079` | `["cpsc_2018/g5/A4079", "cpsc_2018_extra/g4/Q3108"]` | `{"cpsc_2018/g5/A4079": ["284470004"], "cpsc_2018_extra/g4/Q3108": ["427172004", "284470004", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2111` | `["cpsc_2018/g3/A2111", "cpsc_2018_extra/g3/Q2332"]` | `{"cpsc_2018/g3/A2111": ["164889003"], "cpsc_2018_extra/g3/Q2332": ["164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0227` | `["cpsc_2018/g1/A0227", "cpsc_2018_extra/g2/Q1332"]` | `{"cpsc_2018/g1/A0227": ["284470004"], "cpsc_2018_extra/g2/Q1332": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2756` | `["cpsc_2018/g3/A2756", "cpsc_2018_extra/g2/Q1517"]` | `{"cpsc_2018/g3/A2756": ["164889003"], "cpsc_2018_extra/g2/Q1517": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0034` | `["cpsc_2018/g1/A0034", "cpsc_2018_extra/g3/Q2907"]` | `{"cpsc_2018/g1/A0034": ["164931005"], "cpsc_2018_extra/g3/Q2907": ["54329005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2237` | `["cpsc_2018/g3/A2237", "cpsc_2018_extra/g2/Q1948"]` | `{"cpsc_2018/g3/A2237": ["164889003"], "cpsc_2018_extra/g2/Q1948": ["428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3562` | `["cpsc_2018/g4/A3562", "cpsc_2018_extra/g1/Q0414"]` | `{"cpsc_2018/g4/A3562": ["164931005"], "cpsc_2018_extra/g1/Q0414": ["164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0270` | `["cpsc_2018_extra/g1/Q0270", "cpsc_2018_extra/g3/Q2266"]` | `{"cpsc_2018_extra/g1/Q0270": ["413844008", "164867002", "428750005"], "cpsc_2018_extra/g3/Q2266": ["413844008", "164867002", "426177001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3420` | `["cpsc_2018/g4/A3420", "cpsc_2018_extra/g3/Q3030"]` | `{"cpsc_2018/g4/A3420": ["59118001"], "cpsc_2018_extra/g3/Q3030": ["713427006", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3628` | `["cpsc_2018/g4/A3628", "cpsc_2018_extra/g2/Q1113"]` | `{"cpsc_2018/g4/A3628": ["59118001"], "cpsc_2018_extra/g2/Q1113": ["713426002", "713427006", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1564` | `["cpsc_2018/g2/A1564", "cpsc_2018_extra/g3/Q2120"]` | `{"cpsc_2018/g2/A1564": ["270492004"], "cpsc_2018_extra/g3/Q2120": ["270492004", "164867002", "164861001", "426177001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4610` | `["cpsc_2018/g5/A4610", "cpsc_2018_extra/g3/Q3076"]` | `{"cpsc_2018/g5/A4610": ["59118001"], "cpsc_2018_extra/g3/Q3076": ["427172004", "713427006", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g3/Q2147` | `["cpsc_2018_extra/g3/Q2147", "cpsc_2018_extra/g3/Q3105"]` | `{"cpsc_2018_extra/g3/Q2147": ["164865005", "164930006"], "cpsc_2018_extra/g3/Q3105": ["427172004", "54329005", "164865005", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6338` | `["cpsc_2018/g7/A6338", "cpsc_2018_extra/g2/Q2033"]` | `{"cpsc_2018/g7/A6338": ["164884008"], "cpsc_2018_extra/g2/Q2033": ["164867002", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6424` | `["cpsc_2018/g7/A6424", "cpsc_2018_extra/g3/Q2132"]` | `{"cpsc_2018/g7/A6424": ["164884008"], "cpsc_2018_extra/g3/Q2132": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2844` | `["cpsc_2018/g3/A2844", "cpsc_2018_extra/g2/Q1903"]` | `{"cpsc_2018/g3/A2844": ["59118001"], "cpsc_2018_extra/g2/Q1903": ["713427006", "164867002", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4210` | `["cpsc_2018/g5/A4210", "cpsc_2018_extra/g3/Q2221"]` | `{"cpsc_2018/g5/A4210": ["270492004"], "cpsc_2018_extra/g3/Q2221": ["270492004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2558` | `["cpsc_2018/g3/A2558", "cpsc_2018_extra/g1/Q0128"]` | `{"cpsc_2018/g3/A2558": ["164884008"], "cpsc_2018_extra/g1/Q0128": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5774` | `["cpsc_2018/g6/A5774", "cpsc_2018_extra/g1/Q0441"]` | `{"cpsc_2018/g6/A5774": ["164909002"], "cpsc_2018_extra/g1/Q0441": ["251120003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4062` | `["cpsc_2018/g5/A4062", "cpsc_2018_extra/g3/Q2390"]` | `{"cpsc_2018/g5/A4062": ["164889003"], "cpsc_2018_extra/g3/Q2390": ["164867002", "164896001", "164890007"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2729` | `["cpsc_2018/g3/A2729", "cpsc_2018_extra/g2/Q1791"]` | `{"cpsc_2018/g3/A2729": ["164884008"], "cpsc_2018_extra/g2/Q1791": ["427172004", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0839` | `["cpsc_2018_extra/g1/Q0839", "cpsc_2018_extra/g4/Q3203"]` | `{"cpsc_2018_extra/g1/Q0839": ["251164006", "428750005"], "cpsc_2018_extra/g4/Q3203": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0953` | `["cpsc_2018/g1/A0953", "cpsc_2018/g4/A3823"]` | `{"cpsc_2018/g1/A0953": ["284470004"], "cpsc_2018/g4/A3823": ["284470004", "164884008"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0051` | `["cpsc_2018_extra/g1/Q0051", "cpsc_2018_extra/g1/Q0063"]` | `{"cpsc_2018_extra/g1/Q0051": ["164865005", "428750005"], "cpsc_2018_extra/g1/Q0063": ["164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0601` | `["cpsc_2018/g1/A0601", "cpsc_2018_extra/g1/Q0571"]` | `{"cpsc_2018/g1/A0601": ["164889003"], "cpsc_2018_extra/g1/Q0571": ["164889003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3346` | `["cpsc_2018/g4/A3346", "cpsc_2018_extra/g2/Q1336"]` | `{"cpsc_2018/g4/A3346": ["59118001"], "cpsc_2018_extra/g2/Q1336": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5295` | `["cpsc_2018/g6/A5295", "cpsc_2018_extra/g2/Q1452"]` | `{"cpsc_2018/g6/A5295": ["59118001"], "cpsc_2018_extra/g2/Q1452": ["713426002", "713427006", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6213` | `["cpsc_2018/g7/A6213", "cpsc_2018_extra/g2/Q1089"]` | `{"cpsc_2018/g7/A6213": ["284470004"], "cpsc_2018_extra/g2/Q1089": ["427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4595` | `["cpsc_2018/g5/A4595", "cpsc_2018_extra/g3/Q2337"]` | `{"cpsc_2018/g5/A4595": ["270492004"], "cpsc_2018_extra/g3/Q2337": ["270492004", "413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1342` | `["cpsc_2018/g2/A1342", "cpsc_2018_extra/g1/Q0633"]` | `{"cpsc_2018/g2/A1342": ["164909002"], "cpsc_2018_extra/g1/Q0633": ["428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3768` | `["cpsc_2018/g4/A3768", "cpsc_2018_extra/g2/Q1313"]` | `{"cpsc_2018/g4/A3768": ["164884008"], "cpsc_2018_extra/g2/Q1313": ["427172004", "89792004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4410` | `["cpsc_2018/g5/A4410", "cpsc_2018_extra/g1/Q0435"]` | `{"cpsc_2018/g5/A4410": ["164884008"], "cpsc_2018_extra/g1/Q0435": ["427172004", "164861001", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2216` | `["cpsc_2018/g3/A2216", "cpsc_2018_extra/g2/Q1248"]` | `{"cpsc_2018/g3/A2216": ["164884008"], "cpsc_2018_extra/g2/Q1248": ["427172004", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1503` | `["cpsc_2018/g2/A1503", "cpsc_2018_extra/g3/Q2761"]` | `{"cpsc_2018/g2/A1503": ["59118001"], "cpsc_2018_extra/g3/Q2761": ["713426002", "195042002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1796` | `["cpsc_2018/g2/A1796", "cpsc_2018_extra/g2/Q1614"]` | `{"cpsc_2018/g2/A1796": ["284470004"], "cpsc_2018_extra/g2/Q1614": ["284470004", "713426002", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5071` | `["cpsc_2018/g6/A5071", "cpsc_2018_extra/g2/Q1310"]` | `{"cpsc_2018/g6/A5071": ["164884008"], "cpsc_2018_extra/g2/Q1310": ["413844008", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1793` | `["cpsc_2018/g2/A1793", "cpsc_2018_extra/g2/Q1505"]` | `{"cpsc_2018/g2/A1793": ["59118001"], "cpsc_2018_extra/g2/Q1505": ["713427006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2903` | `["cpsc_2018/g3/A2903", "cpsc_2018_extra/g2/Q1552"]` | `{"cpsc_2018/g3/A2903": ["164889003"], "cpsc_2018_extra/g2/Q1552": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5254` | `["cpsc_2018/g6/A5254", "cpsc_2018_extra/g3/Q2392"]` | `{"cpsc_2018/g6/A5254": ["164884008"], "cpsc_2018_extra/g3/Q2392": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1779` | `["cpsc_2018/g2/A1779", "cpsc_2018_extra/g2/Q1177"]` | `{"cpsc_2018/g2/A1779": ["270492004"], "cpsc_2018_extra/g2/Q1177": ["270492004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0421` | `["cpsc_2018/g1/A0421", "cpsc_2018_extra/g2/Q1774"]` | `{"cpsc_2018/g1/A0421": ["164889003"], "cpsc_2018_extra/g2/Q1774": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4194` | `["cpsc_2018/g5/A4194", "cpsc_2018_extra/g3/Q2319"]` | `{"cpsc_2018/g5/A4194": ["164889003"], "cpsc_2018_extra/g3/Q2319": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2536` | `["cpsc_2018/g3/A2536", "cpsc_2018_extra/g2/Q1418"]` | `{"cpsc_2018/g3/A2536": ["164909002"], "cpsc_2018_extra/g2/Q1418": ["251120003", "164867002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5054` | `["cpsc_2018/g6/A5054", "cpsc_2018_extra/g1/Q0178"]` | `{"cpsc_2018/g6/A5054": ["164889003"], "cpsc_2018_extra/g1/Q0178": ["195080001", "164867002", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1107` | `["cpsc_2018/g2/A1107", "cpsc_2018_extra/g2/Q1144"]` | `{"cpsc_2018/g2/A1107": ["59118001"], "cpsc_2018_extra/g2/Q1144": ["713426002", "164867002", "164865005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5961` | `["cpsc_2018/g6/A5961", "cpsc_2018_extra/g1/Q0136"]` | `{"cpsc_2018/g6/A5961": ["59118001"], "cpsc_2018_extra/g1/Q0136": ["713426002", "713427006", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5946` | `["cpsc_2018/g6/A5946", "cpsc_2018_extra/g3/Q2253"]` | `{"cpsc_2018/g6/A5946": ["164884008"], "cpsc_2018_extra/g3/Q2253": ["284470004", "11157007", "427084000", "428750005"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:07778_hr` | `["ptb-xl/g8/HR07777", "ptb-xl/g8/HR07778"]` | `{"ptb-xl/g8/HR07777": ["164884008", "426783006", "55930002"], "ptb-xl/g8/HR07778": ["426783006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5408` | `["cpsc_2018/g6/A5408", "cpsc_2018/g7/A6409", "cpsc_2018_extra/g1/Q0653"]` | `{"cpsc_2018/g6/A5408": ["59118001", "429622005"], "cpsc_2018/g7/A6409": ["59118001", "429622005"], "cpsc_2018_extra/g1/Q0653": ["713426002", "713427006", "164867002", "446358003", "429622005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2156` | `["cpsc_2018/g3/A2156", "cpsc_2018_extra/g2/Q1266", "cpsc_2018_extra/g2/Q1438"]` | `{"cpsc_2018/g3/A2156": ["164931005"], "cpsc_2018_extra/g2/Q1266": ["164930006", "427084000"], "cpsc_2018_extra/g2/Q1438": ["164867002", "164930006", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6581` | `["cpsc_2018/g7/A6581", "cpsc_2018_extra/g3/Q2516"]` | `{"cpsc_2018/g7/A6581": ["59118001"], "cpsc_2018_extra/g3/Q2516": ["713426002", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0840` | `["cpsc_2018/g1/A0840", "cpsc_2018_extra/g1/Q0722"]` | `{"cpsc_2018/g1/A0840": ["164889003"], "cpsc_2018_extra/g1/Q0722": ["195080001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5957` | `["cpsc_2018/g6/A5957", "cpsc_2018_extra/g1/Q0405"]` | `{"cpsc_2018/g6/A5957": ["164909002"], "cpsc_2018_extra/g1/Q0405": ["251120003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6210` | `["cpsc_2018/g7/A6210", "cpsc_2018_extra/g1/Q0103"]` | `{"cpsc_2018/g7/A6210": ["164889003"], "cpsc_2018_extra/g1/Q0103": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1409` | `["cpsc_2018/g2/A1409", "cpsc_2018_extra/g3/Q2780"]` | `{"cpsc_2018/g2/A1409": ["164889003"], "cpsc_2018_extra/g3/Q2780": ["195080001", "164873001", "266249003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0101` | `["cpsc_2018/g1/A0101", "cpsc_2018_extra/g1/Q0048"]` | `{"cpsc_2018/g1/A0101": ["164889003"], "cpsc_2018_extra/g1/Q0048": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3222` | `["cpsc_2018/g4/A3222", "cpsc_2018_extra/g2/Q1942"]` | `{"cpsc_2018/g4/A3222": ["270492004"], "cpsc_2018_extra/g2/Q1942": ["270492004", "54329005", "164865005", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5067` | `["cpsc_2018/g6/A5067", "cpsc_2018_extra/g3/Q2588"]` | `{"cpsc_2018/g6/A5067": ["164884008"], "cpsc_2018_extra/g3/Q2588": ["427172004", "413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2551` | `["cpsc_2018/g3/A2551", "cpsc_2018_extra/g2/Q1349"]` | `{"cpsc_2018/g3/A2551": ["164889003"], "cpsc_2018_extra/g2/Q1349": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4715` | `["cpsc_2018/g5/A4715", "cpsc_2018_extra/g1/Q1020"]` | `{"cpsc_2018/g5/A4715": ["164884008"], "cpsc_2018_extra/g1/Q1020": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1802` | `["cpsc_2018/g2/A1802", "cpsc_2018_extra/g3/Q2910"]` | `{"cpsc_2018/g2/A1802": ["164931005"], "cpsc_2018_extra/g3/Q2910": ["164873001", "164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4904` | `["cpsc_2018/g5/A4904", "cpsc_2018_extra/g2/Q1974"]` | `{"cpsc_2018/g5/A4904": ["164884008"], "cpsc_2018_extra/g2/Q1974": ["427172004"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3746` | `["cpsc_2018/g4/A3746", "cpsc_2018_extra/g1/Q0050"]` | `{"cpsc_2018/g4/A3746": ["270492004"], "cpsc_2018_extra/g1/Q0050": ["270492004", "427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:01371_hr` | `["ptb-xl/g2/HR01371", "ptb-xl/g14/HR13796"]` | `{"ptb-xl/g14/HR13796": ["164865005", "270492004", "426783006"], "ptb-xl/g2/HR01371": ["164865005", "270492004", "426783006", "698252002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1291` | `["cpsc_2018/g2/A1291", "cpsc_2018_extra/g1/Q0727"]` | `{"cpsc_2018/g2/A1291": ["164889003"], "cpsc_2018_extra/g1/Q0727": ["195080001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1476` | `["cpsc_2018/g2/A1476", "cpsc_2018_extra/g2/Q1377"]` | `{"cpsc_2018/g2/A1476": ["59118001"], "cpsc_2018_extra/g2/Q1377": ["713427006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g2/Q1704` | `["cpsc_2018_extra/g2/Q1704", "cpsc_2018_extra/g3/Q2117"]` | `{"cpsc_2018_extra/g2/Q1704": ["413844008", "164890007", "428750005"], "cpsc_2018_extra/g3/Q2117": ["413844008", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0767` | `["cpsc_2018/g1/A0767", "cpsc_2018_extra/g3/Q2913"]` | `{"cpsc_2018/g1/A0767": ["284470004"], "cpsc_2018_extra/g3/Q2913": ["427172004", "284470004", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0686` | `["cpsc_2018_extra/g1/Q0686", "cpsc_2018_extra/g3/Q2289"]` | `{"cpsc_2018_extra/g1/Q0686": ["164873001", "164867002", "164865005", "428750005", "427084000"], "cpsc_2018_extra/g3/Q2289": ["164867002", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4201` | `["cpsc_2018/g5/A4201", "cpsc_2018_extra/g1/Q0648"]` | `{"cpsc_2018/g5/A4201": ["59118001"], "cpsc_2018_extra/g1/Q0648": ["713426002", "713427006", "446813000", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1275` | `["cpsc_2018/g2/A1275", "cpsc_2018_extra/g2/Q2075"]` | `{"cpsc_2018/g2/A1275": ["164909002"], "cpsc_2018_extra/g2/Q2075": ["251120003", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2652` | `["cpsc_2018/g3/A2652", "cpsc_2018/g6/A5074", "cpsc_2018_extra/g2/Q1856"]` | `{"cpsc_2018/g3/A2652": ["59118001", "284470004"], "cpsc_2018/g6/A5074": ["59118001", "284470004"], "cpsc_2018_extra/g2/Q1856": ["713426002", "713427006", "164867002", "427393009", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2681` | `["cpsc_2018/g3/A2681", "cpsc_2018_extra/g2/Q1671"]` | `{"cpsc_2018/g3/A2681": ["284470004"], "cpsc_2018_extra/g2/Q1671": ["284470004", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0083` | `["cpsc_2018_extra/g1/Q0083", "cpsc_2018_extra/g2/Q1587"]` | `{"cpsc_2018_extra/g1/Q0083": ["164867002", "428750005", "426627000"], "cpsc_2018_extra/g2/Q1587": ["164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3197` | `["cpsc_2018/g4/A3197", "cpsc_2018_extra/g2/Q1524"]` | `{"cpsc_2018/g4/A3197": ["164909002"], "cpsc_2018_extra/g2/Q1524": ["270492004", "251120003", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2230` | `["cpsc_2018/g3/A2230", "cpsc_2018_extra/g3/Q2431", "cpsc_2018_extra/g3/Q3064"]` | `{"cpsc_2018/g3/A2230": ["164889003"], "cpsc_2018_extra/g3/Q2431": ["427172004", "164867002", "164889003", "428750005"], "cpsc_2018_extra/g3/Q3064": ["195080001", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6757` | `["cpsc_2018/g7/A6757", "cpsc_2018_extra/g3/Q2904"]` | `{"cpsc_2018/g7/A6757": ["270492004"], "cpsc_2018_extra/g3/Q2904": ["270492004", "427172004", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1345` | `["cpsc_2018/g2/A1345", "cpsc_2018_extra/g3/Q2887", "cpsc_2018_extra/g4/Q3371"]` | `{"cpsc_2018/g2/A1345": ["59118001"], "cpsc_2018_extra/g3/Q2887": ["713426002", "713427006", "164867002", "164930006"], "cpsc_2018_extra/g4/Q3371": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3432` | `["cpsc_2018/g4/A3432", "cpsc_2018_extra/g3/Q2410"]` | `{"cpsc_2018/g4/A3432": ["164889003"], "cpsc_2018_extra/g3/Q2410": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6609` | `["cpsc_2018/g7/A6609", "cpsc_2018_extra/g2/Q1299"]` | `{"cpsc_2018/g7/A6609": ["164889003"], "cpsc_2018_extra/g2/Q1299": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1648` | `["cpsc_2018/g2/A1648", "cpsc_2018/g6/A5115", "cpsc_2018_extra/g1/Q0692"]` | `{"cpsc_2018/g2/A1648": ["164889003", "59118001"], "cpsc_2018/g6/A5115": ["164889003", "59118001"], "cpsc_2018_extra/g1/Q0692": ["713426002", "713427006", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3844` | `["cpsc_2018/g4/A3844", "cpsc_2018_extra/g1/Q0181"]` | `{"cpsc_2018/g4/A3844": ["59118001"], "cpsc_2018_extra/g1/Q0181": ["713427006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5629` | `["cpsc_2018/g6/A5629", "cpsc_2018_extra/g2/Q1035"]` | `{"cpsc_2018/g6/A5629": ["164889003"], "cpsc_2018_extra/g2/Q1035": ["195080001", "164873001", "266249003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3118` | `["cpsc_2018/g4/A3118", "cpsc_2018_extra/g2/Q1062"]` | `{"cpsc_2018/g4/A3118": ["429622005"], "cpsc_2018_extra/g2/Q1062": ["164867002", "429622005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g2/Q1876` | `["cpsc_2018_extra/g2/Q1876", "cpsc_2018_extra/g3/Q2459"]` | `{"cpsc_2018_extra/g2/Q1876": ["164867002"], "cpsc_2018_extra/g3/Q2459": ["164867002", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4922` | `["cpsc_2018/g5/A4922", "cpsc_2018_extra/g2/Q1759"]` | `{"cpsc_2018/g5/A4922": ["59118001"], "cpsc_2018_extra/g2/Q1759": ["713427006", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3096` | `["cpsc_2018/g4/A3096", "cpsc_2018_extra/g3/Q2323"]` | `{"cpsc_2018/g4/A3096": ["164884008"], "cpsc_2018_extra/g3/Q2323": ["427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5023` | `["cpsc_2018/g6/A5023", "cpsc_2018_extra/g2/Q1652"]` | `{"cpsc_2018/g6/A5023": ["164889003"], "cpsc_2018_extra/g2/Q1652": ["413844008", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3533` | `["cpsc_2018/g4/A3533", "cpsc_2018_extra/g2/Q1871"]` | `{"cpsc_2018/g4/A3533": ["59118001"], "cpsc_2018_extra/g2/Q1871": ["713426002", "713427006", "164867002", "427084000", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1398` | `["cpsc_2018/g2/A1398", "cpsc_2018_extra/g2/Q1158"]` | `{"cpsc_2018/g2/A1398": ["59118001"], "cpsc_2018_extra/g2/Q1158": ["713426002", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2800` | `["cpsc_2018/g3/A2800", "cpsc_2018_extra/g3/Q2076"]` | `{"cpsc_2018/g3/A2800": ["59118001"], "cpsc_2018_extra/g3/Q2076": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4455` | `["cpsc_2018/g5/A4455", "cpsc_2018_extra/g3/Q2681"]` | `{"cpsc_2018/g5/A4455": ["164931005"], "cpsc_2018_extra/g3/Q2681": ["164865005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0720` | `["cpsc_2018/g1/A0720", "cpsc_2018_extra/g2/Q1300"]` | `{"cpsc_2018/g1/A0720": ["59118001"], "cpsc_2018_extra/g2/Q1300": ["713427006", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0633` | `["cpsc_2018/g1/A0633", "cpsc_2018_extra/g4/Q3321"]` | `{"cpsc_2018/g1/A0633": ["59118001"], "cpsc_2018_extra/g4/Q3321": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0920` | `["cpsc_2018/g1/A0920", "cpsc_2018_extra/g4/Q3337"]` | `{"cpsc_2018/g1/A0920": ["59118001"], "cpsc_2018_extra/g4/Q3337": ["713426002", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1120` | `["cpsc_2018/g2/A1120", "cpsc_2018_extra/g1/Q0316"]` | `{"cpsc_2018/g2/A1120": ["429622005"], "cpsc_2018_extra/g1/Q0316": ["429622005", "164861001"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:09824_hr` | `["ptb-xl/g6/HR05817", "ptb-xl/g10/HR09824"]` | `{"ptb-xl/g10/HR09824": ["426783006"], "ptb-xl/g6/HR05817": ["164934002", "426783006"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:13803_hr` | `["ptb-xl/g1/HR00142", "ptb-xl/g14/HR13803"]` | `{"ptb-xl/g1/HR00142": ["164865005", "426783006"], "ptb-xl/g14/HR13803": ["426783006", "55930002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g2/Q1170` | `["cpsc_2018_extra/g2/Q1170", "cpsc_2018_extra/g2/Q1726"]` | `{"cpsc_2018_extra/g2/Q1170": ["413844008", "164867002", "164865005", "428750005"], "cpsc_2018_extra/g2/Q1726": ["413844008", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6530` | `["cpsc_2018/g7/A6530", "cpsc_2018_extra/g1/Q0910"]` | `{"cpsc_2018/g7/A6530": ["284470004"], "cpsc_2018_extra/g1/Q0910": ["427172004", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1626` | `["cpsc_2018/g2/A1626", "cpsc_2018_extra/g4/Q3450"]` | `{"cpsc_2018/g2/A1626": ["164889003"], "cpsc_2018_extra/g4/Q3450": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0865` | `["cpsc_2018/g1/A0865", "cpsc_2018_extra/g1/Q0995"]` | `{"cpsc_2018/g1/A0865": ["284470004"], "cpsc_2018_extra/g1/Q0995": ["427172004", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4476` | `["cpsc_2018/g5/A4476", "cpsc_2018_extra/g2/Q1879"]` | `{"cpsc_2018/g5/A4476": ["164889003"], "cpsc_2018_extra/g2/Q1879": ["413844008", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g2/Q1196` | `["cpsc_2018_extra/g2/Q1196", "cpsc_2018_extra/g3/Q2534"]` | `{"cpsc_2018_extra/g2/Q1196": ["427172004", "164890007", "428750005"], "cpsc_2018_extra/g3/Q2534": ["427172004", "17338001", "164890007", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3639` | `["cpsc_2018/g4/A3639", "cpsc_2018_extra/g3/Q2282"]` | `{"cpsc_2018/g4/A3639": ["164884008"], "cpsc_2018_extra/g3/Q2282": ["427172004", "426177001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0619` | `["cpsc_2018/g1/A0619", "cpsc_2018_extra/g2/Q1070"]` | `{"cpsc_2018/g1/A0619": ["270492004"], "cpsc_2018_extra/g2/Q1070": ["270492004", "413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3853` | `["cpsc_2018/g4/A3853", "cpsc_2018_extra/g1/Q0984"]` | `{"cpsc_2018/g4/A3853": ["164884008"], "cpsc_2018_extra/g1/Q0984": ["63593006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0061` | `["cpsc_2018/g1/A0061", "cpsc_2018_extra/g4/Q3176"]` | `{"cpsc_2018/g1/A0061": ["164889003"], "cpsc_2018_extra/g4/Q3176": ["195080001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g2/Q1617` | `["cpsc_2018_extra/g2/Q1617", "cpsc_2018_extra/g3/Q2893", "cpsc_2018_extra/g4/Q3122"]` | `{"cpsc_2018_extra/g2/Q1617": ["428750005", "427084000"], "cpsc_2018_extra/g3/Q2893": ["164867002", "428750005", "427084000"], "cpsc_2018_extra/g4/Q3122": ["195080001", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3210` | `["cpsc_2018/g4/A3210", "cpsc_2018_extra/g2/Q1167"]` | `{"cpsc_2018/g4/A3210": ["164884008"], "cpsc_2018_extra/g2/Q1167": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3946` | `["cpsc_2018/g4/A3946", "cpsc_2018_extra/g1/Q0754"]` | `{"cpsc_2018/g4/A3946": ["429622005"], "cpsc_2018_extra/g1/Q0754": ["704997005", "164873001", "164867002", "429622005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3685` | `["cpsc_2018/g4/A3685", "cpsc_2018_extra/g2/Q1794"]` | `{"cpsc_2018/g4/A3685": ["164889003"], "cpsc_2018_extra/g2/Q1794": ["195080001", "164867002", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0697` | `["cpsc_2018/g1/A0697", "cpsc_2018_extra/g3/Q2834"]` | `{"cpsc_2018/g1/A0697": ["164884008"], "cpsc_2018_extra/g3/Q2834": ["63593006", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4740` | `["cpsc_2018/g5/A4740", "cpsc_2018_extra/g3/Q2500"]` | `{"cpsc_2018/g5/A4740": ["270492004"], "cpsc_2018_extra/g3/Q2500": ["270492004", "413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2851` | `["cpsc_2018/g3/A2851", "cpsc_2018_extra/g2/Q1122"]` | `{"cpsc_2018/g3/A2851": ["164909002"], "cpsc_2018_extra/g2/Q1122": ["251120003", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5837` | `["cpsc_2018/g6/A5837", "cpsc_2018_extra/g1/Q0767"]` | `{"cpsc_2018/g6/A5837": ["164889003"], "cpsc_2018_extra/g1/Q0767": ["195080001", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0836` | `["cpsc_2018_extra/g1/Q0836", "cpsc_2018_extra/g2/Q1840"]` | `{"cpsc_2018_extra/g1/Q0836": ["428750005", "427084000"], "cpsc_2018_extra/g2/Q1840": ["164865005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0469` | `["cpsc_2018/g1/A0469", "cpsc_2018_extra/g3/Q2387", "cpsc_2018_extra/g3/Q3087"]` | `{"cpsc_2018/g1/A0469": ["164931005"], "cpsc_2018_extra/g3/Q2387": ["164931005"], "cpsc_2018_extra/g3/Q3087": ["427172004"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5884` | `["cpsc_2018/g6/A5884", "cpsc_2018_extra/g3/Q2791"]` | `{"cpsc_2018/g6/A5884": ["164889003"], "cpsc_2018_extra/g3/Q2791": ["164867002", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0198` | `["cpsc_2018_extra/g1/Q0198", "cpsc_2018_extra/g3/Q2902"]` | `{"cpsc_2018_extra/g1/Q0198": ["164867002", "164865005", "428750005", "427084000"], "cpsc_2018_extra/g3/Q2902": ["54329005", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0887` | `["cpsc_2018/g1/A0887", "cpsc_2018_extra/g3/Q2701"]` | `{"cpsc_2018/g1/A0887": ["164889003"], "cpsc_2018_extra/g3/Q2701": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3917` | `["cpsc_2018/g4/A3917", "cpsc_2018_extra/g2/Q1141"]` | `{"cpsc_2018/g4/A3917": ["164889003"], "cpsc_2018_extra/g2/Q1141": ["713426002", "713427006", "195080001", "29320008"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0630` | `["cpsc_2018/g1/A0630", "cpsc_2018_extra/g3/Q2118"]` | `{"cpsc_2018/g1/A0630": ["164909002"], "cpsc_2018_extra/g3/Q2118": ["251120003", "426177001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0261` | `["cpsc_2018/g1/A0261", "cpsc_2018_extra/g2/Q1308"]` | `{"cpsc_2018/g1/A0261": ["59118001"], "cpsc_2018_extra/g2/Q1308": ["713426002", "427172004", "713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5005` | `["cpsc_2018/g6/A5005", "cpsc_2018_extra/g1/Q0968"]` | `{"cpsc_2018/g6/A5005": ["270492004"], "cpsc_2018_extra/g1/Q0968": ["270492004", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5776` | `["cpsc_2018/g6/A5776", "cpsc_2018_extra/g3/Q2942"]` | `{"cpsc_2018/g6/A5776": ["59118001"], "cpsc_2018_extra/g3/Q2942": ["713426002", "164867002", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1290` | `["cpsc_2018/g2/A1290", "cpsc_2018_extra/g3/Q2512"]` | `{"cpsc_2018/g2/A1290": ["429622005"], "cpsc_2018_extra/g3/Q2512": ["164867002", "429622005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4894` | `["cpsc_2018/g5/A4894", "cpsc_2018_extra/g4/Q3209"]` | `{"cpsc_2018/g5/A4894": ["270492004"], "cpsc_2018_extra/g4/Q3209": ["270492004", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6279` | `["cpsc_2018/g7/A6279", "cpsc_2018_extra/g1/Q0884"]` | `{"cpsc_2018/g7/A6279": ["164909002"], "cpsc_2018_extra/g1/Q0884": ["251120003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1041` | `["cpsc_2018/g2/A1041", "cpsc_2018/g3/A2176", "cpsc_2018_extra/g2/Q1179"]` | `{"cpsc_2018/g2/A1041": ["164889003", "164909002"], "cpsc_2018/g3/A2176": ["164889003", "164909002"], "cpsc_2018_extra/g2/Q1179": ["251120003", "427172004", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1196` | `["cpsc_2018/g2/A1196", "cpsc_2018_extra/g2/Q1805"]` | `{"cpsc_2018/g2/A1196": ["59118001"], "cpsc_2018_extra/g2/Q1805": ["164867002", "59118001", "164917005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0504` | `["cpsc_2018/g1/A0504", "cpsc_2018_extra/g1/Q0183"]` | `{"cpsc_2018/g1/A0504": ["164889003"], "cpsc_2018_extra/g1/Q0183": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0093` | `["cpsc_2018/g1/A0093", "cpsc_2018_extra/g1/Q0813"]` | `{"cpsc_2018/g1/A0093": ["164931005"], "cpsc_2018_extra/g1/Q0813": ["65778007", "164873001", "164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5092` | `["cpsc_2018/g6/A5092", "cpsc_2018_extra/g2/Q1594"]` | `{"cpsc_2018/g6/A5092": ["164931005"], "cpsc_2018_extra/g2/Q1594": ["54329005", "164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5439` | `["cpsc_2018/g6/A5439", "cpsc_2018_extra/g3/Q3002"]` | `{"cpsc_2018/g6/A5439": ["164931005"], "cpsc_2018_extra/g3/Q3002": ["164867002", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2747` | `["cpsc_2018/g3/A2747", "cpsc_2018_extra/g3/Q3101"]` | `{"cpsc_2018/g3/A2747": ["270492004", "284470004"], "cpsc_2018_extra/g3/Q3101": ["251170000", "270492004", "251180001", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1856` | `["cpsc_2018/g2/A1856", "cpsc_2018_extra/g3/Q2235"]` | `{"cpsc_2018/g2/A1856": ["164889003"], "cpsc_2018_extra/g3/Q2235": ["164867002", "429622005", "164861001", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4524` | `["cpsc_2018/g5/A4524", "cpsc_2018_extra/g2/Q1550"]` | `{"cpsc_2018/g5/A4524": ["270492004"], "cpsc_2018_extra/g2/Q1550": ["270492004", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6869` | `["cpsc_2018/g7/A6869", "cpsc_2018_extra/g2/Q1762"]` | `{"cpsc_2018/g7/A6869": ["164889003"], "cpsc_2018_extra/g2/Q1762": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6247` | `["cpsc_2018/g7/A6247", "cpsc_2018_extra/g1/Q0538"]` | `{"cpsc_2018/g7/A6247": ["270492004"], "cpsc_2018_extra/g1/Q0538": ["270492004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5929` | `["cpsc_2018/g6/A5929", "cpsc_2018/g7/A6527", "cpsc_2018_extra/g2/Q1564"]` | `{"cpsc_2018/g6/A5929": ["164889003", "59118001"], "cpsc_2018/g7/A6527": ["164889003", "59118001"], "cpsc_2018_extra/g2/Q1564": ["713426002", "713427006", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3433` | `["cpsc_2018/g4/A3433", "cpsc_2018_extra/g2/Q1734"]` | `{"cpsc_2018/g4/A3433": ["164889003"], "cpsc_2018_extra/g2/Q1734": ["195080001", "164867002", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1225` | `["cpsc_2018/g2/A1225", "cpsc_2018_extra/g4/Q3342"]` | `{"cpsc_2018/g2/A1225": ["164884008"], "cpsc_2018_extra/g4/Q3342": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0205` | `["cpsc_2018/g1/A0205", "cpsc_2018_extra/g1/Q1026"]` | `{"cpsc_2018/g1/A0205": ["164889003"], "cpsc_2018_extra/g1/Q1026": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1657` | `["cpsc_2018/g2/A1657", "cpsc_2018_extra/g4/Q3112"]` | `{"cpsc_2018/g2/A1657": ["164931005"], "cpsc_2018_extra/g4/Q3112": ["164931005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6060` | `["cpsc_2018/g7/A6060", "cpsc_2018_extra/g2/Q1860"]` | `{"cpsc_2018/g7/A6060": ["164889003"], "cpsc_2018_extra/g2/Q1860": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6191` | `["cpsc_2018/g7/A6191", "cpsc_2018_extra/g2/Q1320"]` | `{"cpsc_2018/g7/A6191": ["164884008"], "cpsc_2018_extra/g2/Q1320": ["63593006", "195080001", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2213` | `["cpsc_2018/g3/A2213", "cpsc_2018_extra/g4/Q3316"]` | `{"cpsc_2018/g3/A2213": ["59118001"], "cpsc_2018_extra/g4/Q3316": ["713426002", "713427006", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g3/Q2176` | `["cpsc_2018_extra/g3/Q2176", "cpsc_2018_extra/g3/Q2612"]` | `{"cpsc_2018_extra/g3/Q2176": ["27885002", "164867002", "164861001", "426177001"], "cpsc_2018_extra/g3/Q2612": ["27885002", "164861001", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2790` | `["cpsc_2018/g3/A2790", "cpsc_2018_extra/g1/Q0702"]` | `{"cpsc_2018/g3/A2790": ["59118001"], "cpsc_2018_extra/g1/Q0702": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1839` | `["cpsc_2018/g2/A1839", "cpsc_2018_extra/g3/Q2530"]` | `{"cpsc_2018/g2/A1839": ["164931005"], "cpsc_2018_extra/g3/Q2530": ["27885002", "251120003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1033` | `["cpsc_2018/g2/A1033", "cpsc_2018_extra/g1/Q0013"]` | `{"cpsc_2018/g2/A1033": ["164884008"], "cpsc_2018_extra/g1/Q0013": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:07780_hr` | `["ptb-xl/g8/HR07779", "ptb-xl/g8/HR07780"]` | `{"ptb-xl/g8/HR07779": ["164861001", "164865005", "164873001", "426783006", "445118002", "67741000119109"], "ptb-xl/g8/HR07780": ["164861001", "164865005", "164873001", "426783006", "445118002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0791` | `["cpsc_2018/g1/A0791", "cpsc_2018_extra/g1/Q0394"]` | `{"cpsc_2018/g1/A0791": ["284470004"], "cpsc_2018_extra/g1/Q0394": ["427172004", "413844008", "284470004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0244` | `["cpsc_2018/g1/A0244", "cpsc_2018_extra/g4/Q3296"]` | `{"cpsc_2018/g1/A0244": ["164909002"], "cpsc_2018_extra/g4/Q3296": ["251120003", "428750005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5979` | `["cpsc_2018/g6/A5979", "cpsc_2018_extra/g1/Q0461"]` | `{"cpsc_2018/g6/A5979": ["284470004"], "cpsc_2018_extra/g1/Q0461": ["427172004", "65778007", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0009` | `["cpsc_2018/g1/A0009", "cpsc_2018_extra/g4/Q3490"]` | `{"cpsc_2018/g1/A0009": ["164889003"], "cpsc_2018_extra/g4/Q3490": ["164867002", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4688` | `["cpsc_2018/g5/A4688", "cpsc_2018_extra/g2/Q1072"]` | `{"cpsc_2018/g5/A4688": ["164931005"], "cpsc_2018_extra/g2/Q1072": ["54329005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3931` | `["cpsc_2018/g4/A3931", "cpsc_2018_extra/g3/Q2628"]` | `{"cpsc_2018/g4/A3931": ["59118001"], "cpsc_2018_extra/g3/Q2628": ["427172004", "713426002", "713427006", "164867002", "164889003", "713422000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1737` | `["cpsc_2018/g2/A1737", "cpsc_2018_extra/g1/Q0585"]` | `{"cpsc_2018/g2/A1737": ["164909002"], "cpsc_2018_extra/g1/Q0585": ["251120003", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0328` | `["cpsc_2018/g1/A0328", "cpsc_2018_extra/g1/Q0972"]` | `{"cpsc_2018/g1/A0328": ["270492004"], "cpsc_2018_extra/g1/Q0972": ["270492004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5255` | `["cpsc_2018/g6/A5255", "cpsc_2018_extra/g3/Q2539"]` | `{"cpsc_2018/g6/A5255": ["59118001"], "cpsc_2018_extra/g3/Q2539": ["713426002", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6457` | `["cpsc_2018/g7/A6457", "cpsc_2018_extra/g1/Q0026"]` | `{"cpsc_2018/g7/A6457": ["284470004"], "cpsc_2018_extra/g1/Q0026": ["284470004", "713422000", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3200` | `["cpsc_2018/g4/A3200", "cpsc_2018_extra/g3/Q2165"]` | `{"cpsc_2018/g4/A3200": ["59118001"], "cpsc_2018_extra/g3/Q2165": ["713427006", "164867002", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4734` | `["cpsc_2018/g5/A4734", "cpsc_2018_extra/g1/Q0474"]` | `{"cpsc_2018/g5/A4734": ["164931005"], "cpsc_2018_extra/g1/Q0474": ["164865005", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3397` | `["cpsc_2018/g4/A3397", "cpsc_2018_extra/g2/Q2008"]` | `{"cpsc_2018/g4/A3397": ["164889003"], "cpsc_2018_extra/g2/Q2008": ["413844008", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2659` | `["cpsc_2018/g3/A2659", "cpsc_2018_extra/g3/Q2560"]` | `{"cpsc_2018/g3/A2659": ["164889003"], "cpsc_2018_extra/g3/Q2560": ["27885002", "251120003", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1958` | `["cpsc_2018/g2/A1958", "cpsc_2018_extra/g3/Q2905"]` | `{"cpsc_2018/g2/A1958": ["164889003"], "cpsc_2018_extra/g3/Q2905": ["164867002", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0978` | `["cpsc_2018/g1/A0978", "cpsc_2018_extra/g2/Q1337"]` | `{"cpsc_2018/g1/A0978": ["164931005"], "cpsc_2018_extra/g2/Q1337": ["164867002", "164931005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2515` | `["cpsc_2018/g3/A2515", "cpsc_2018_extra/g3/Q2636"]` | `{"cpsc_2018/g3/A2515": ["164889003"], "cpsc_2018_extra/g3/Q2636": ["413844008", "164867002", "164865005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3163` | `["cpsc_2018/g4/A3163", "cpsc_2018_extra/g4/Q3470"]` | `{"cpsc_2018/g4/A3163": ["59118001"], "cpsc_2018_extra/g4/Q3470": ["713427006", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3270` | `["cpsc_2018/g4/A3270", "cpsc_2018_extra/g1/Q0863", "cpsc_2018_extra/g2/Q1335"]` | `{"cpsc_2018/g4/A3270": ["270492004"], "cpsc_2018_extra/g1/Q0863": ["270492004", "17338001", "164865005"], "cpsc_2018_extra/g2/Q1335": ["270492004", "427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6613` | `["cpsc_2018/g7/A6613", "cpsc_2018_extra/g3/Q2163"]` | `{"cpsc_2018/g7/A6613": ["164931005"], "cpsc_2018_extra/g3/Q2163": ["54329005", "164873001", "164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3985` | `["cpsc_2018/g4/A3985", "cpsc_2018_extra/g2/Q1379"]` | `{"cpsc_2018/g4/A3985": ["164889003"], "cpsc_2018_extra/g2/Q1379": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6018` | `["cpsc_2018/g7/A6018", "cpsc_2018_extra/g3/Q2662"]` | `{"cpsc_2018/g7/A6018": ["164909002"], "cpsc_2018_extra/g3/Q2662": ["251120003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1991` | `["cpsc_2018/g2/A1991", "cpsc_2018_extra/g3/Q2164"]` | `{"cpsc_2018/g2/A1991": ["284470004"], "cpsc_2018_extra/g3/Q2164": ["284470004", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5159` | `["cpsc_2018/g6/A5159", "cpsc_2018_extra/g3/Q2572"]` | `{"cpsc_2018/g6/A5159": ["164889003"], "cpsc_2018_extra/g3/Q2572": ["164889003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5162` | `["cpsc_2018/g6/A5162", "cpsc_2018_extra/g1/Q0184"]` | `{"cpsc_2018/g6/A5162": ["270492004"], "cpsc_2018_extra/g1/Q0184": ["270492004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1598` | `["cpsc_2018/g2/A1598", "cpsc_2018_extra/g2/Q1067"]` | `{"cpsc_2018/g2/A1598": ["164889003"], "cpsc_2018_extra/g2/Q1067": ["195080001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6222` | `["cpsc_2018/g7/A6222", "cpsc_2018_extra/g3/Q2122"]` | `{"cpsc_2018/g7/A6222": ["164889003"], "cpsc_2018_extra/g3/Q2122": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2504` | `["cpsc_2018/g3/A2504", "cpsc_2018_extra/g2/Q1689"]` | `{"cpsc_2018/g3/A2504": ["270492004"], "cpsc_2018_extra/g2/Q1689": ["270492004", "164861001", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5230` | `["cpsc_2018/g6/A5230", "cpsc_2018_extra/g3/Q2246"]` | `{"cpsc_2018/g6/A5230": ["164884008"], "cpsc_2018_extra/g3/Q2246": ["427172004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5828` | `["cpsc_2018/g6/A5828", "cpsc_2018_extra/g3/Q2177"]` | `{"cpsc_2018/g6/A5828": ["429622005"], "cpsc_2018_extra/g3/Q2177": ["63593006", "429622005", "195126007", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5973` | `["cpsc_2018/g6/A5973", "cpsc_2018_extra/g1/Q0223"]` | `{"cpsc_2018/g6/A5973": ["164909002"], "cpsc_2018_extra/g1/Q0223": ["251120003", "164873001", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2307` | `["cpsc_2018/g3/A2307", "cpsc_2018_extra/g3/Q2645"]` | `{"cpsc_2018/g3/A2307": ["164931005"], "cpsc_2018_extra/g3/Q2645": ["164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5673` | `["cpsc_2018/g6/A5673", "cpsc_2018_extra/g4/Q3436"]` | `{"cpsc_2018/g6/A5673": ["164931005"], "cpsc_2018_extra/g4/Q3436": ["54329005", "164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3192` | `["cpsc_2018/g4/A3192", "cpsc_2018_extra/g2/Q1797"]` | `{"cpsc_2018/g4/A3192": ["164889003"], "cpsc_2018_extra/g2/Q1797": ["164867002", "164889003", "713422000", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6648` | `["cpsc_2018/g7/A6648", "cpsc_2018_extra/g4/Q3485"]` | `{"cpsc_2018/g7/A6648": ["164909002"], "cpsc_2018_extra/g4/Q3485": ["251120003", "164873001", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1575` | `["cpsc_2018/g2/A1575", "cpsc_2018_extra/g2/Q1234"]` | `{"cpsc_2018/g2/A1575": ["164889003"], "cpsc_2018_extra/g2/Q1234": ["164867002", "429622005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5648` | `["cpsc_2018/g6/A5648", "cpsc_2018_extra/g1/Q0495"]` | `{"cpsc_2018/g6/A5648": ["59118001"], "cpsc_2018_extra/g1/Q0495": ["713426002", "270492004", "713427006", "164867002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2474` | `["cpsc_2018/g3/A2474", "cpsc_2018_extra/g1/Q0335"]` | `{"cpsc_2018/g3/A2474": ["164931005"], "cpsc_2018_extra/g1/Q0335": ["164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6728` | `["cpsc_2018/g7/A6728", "cpsc_2018_extra/g3/Q2998"]` | `{"cpsc_2018/g7/A6728": ["164889003"], "cpsc_2018_extra/g3/Q2998": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1677` | `["cpsc_2018/g2/A1677", "cpsc_2018_extra/g2/Q1937"]` | `{"cpsc_2018/g2/A1677": ["164884008"], "cpsc_2018_extra/g2/Q1937": ["63593006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3268` | `["cpsc_2018/g4/A3268", "cpsc_2018_extra/g4/Q3266"]` | `{"cpsc_2018/g4/A3268": ["284470004"], "cpsc_2018_extra/g4/Q3266": ["284470004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5681` | `["cpsc_2018/g6/A5681", "cpsc_2018_extra/g2/Q2057"]` | `{"cpsc_2018/g6/A5681": ["284470004"], "cpsc_2018_extra/g2/Q2057": ["284470004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6662` | `["cpsc_2018/g7/A6662", "cpsc_2018_extra/g2/Q1495"]` | `{"cpsc_2018/g7/A6662": ["59118001"], "cpsc_2018_extra/g2/Q1495": ["713426002", "713427006", "164890007"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1322` | `["cpsc_2018/g2/A1322", "cpsc_2018_extra/g4/Q3496"]` | `{"cpsc_2018/g2/A1322": ["164884008"], "cpsc_2018_extra/g4/Q3496": ["63593006", "164873001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0188` | `["cpsc_2018_extra/g1/Q0188", "cpsc_2018_extra/g4/Q3310"]` | `{"cpsc_2018_extra/g1/Q0188": ["164867002", "164865005", "427084000"], "cpsc_2018_extra/g4/Q3310": ["164867002", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5877` | `["cpsc_2018/g6/A5877", "cpsc_2018_extra/g1/Q0772"]` | `{"cpsc_2018/g6/A5877": ["270492004"], "cpsc_2018_extra/g1/Q0772": ["270492004", "164861001"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:11816_hr` | `["ptb-xl/g12/HR11814", "ptb-xl/g12/HR11815", "ptb-xl/g12/HR11816"]` | `{"ptb-xl/g12/HR11814": ["426783006"], "ptb-xl/g12/HR11815": ["426783006"], "ptb-xl/g12/HR11816": ["426783006", "445118002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1504` | `["cpsc_2018/g2/A1504", "cpsc_2018_extra/g2/Q1389"]` | `{"cpsc_2018/g2/A1504": ["164889003"], "cpsc_2018_extra/g2/Q1389": ["164873001", "195080001", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1516` | `["cpsc_2018/g2/A1516", "cpsc_2018_extra/g3/Q2396"]` | `{"cpsc_2018/g2/A1516": ["284470004"], "cpsc_2018_extra/g3/Q2396": ["164867002", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g3/Q2270` | `["cpsc_2018_extra/g3/Q2270", "cpsc_2018_extra/g3/Q2478"]` | `{"cpsc_2018_extra/g3/Q2270": ["164867002", "427084000", "428750005"], "cpsc_2018_extra/g3/Q2478": ["164867002", "446813000", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6069` | `["cpsc_2018/g7/A6069", "cpsc_2018_extra/g1/Q0799", "cpsc_2018_extra/g3/Q2869"]` | `{"cpsc_2018/g7/A6069": ["164931005"], "cpsc_2018_extra/g1/Q0799": ["54329005", "164865005", "164931005"], "cpsc_2018_extra/g3/Q2869": ["54329005", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1757` | `["cpsc_2018/g2/A1757", "cpsc_2018_extra/g4/Q3411"]` | `{"cpsc_2018/g2/A1757": ["164889003"], "cpsc_2018_extra/g4/Q3411": ["413844008", "164865005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4123` | `["cpsc_2018/g5/A4123", "cpsc_2018_extra/g2/Q1858"]` | `{"cpsc_2018/g5/A4123": ["164889003"], "cpsc_2018_extra/g2/Q1858": ["164889003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6475` | `["cpsc_2018/g7/A6475", "cpsc_2018_extra/g2/Q1442"]` | `{"cpsc_2018/g7/A6475": ["164909002"], "cpsc_2018_extra/g2/Q1442": ["251120003", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4049` | `["cpsc_2018/g5/A4049", "cpsc_2018_extra/g1/Q0087"]` | `{"cpsc_2018/g5/A4049": ["429622005"], "cpsc_2018_extra/g1/Q0087": ["429622005", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3233` | `["cpsc_2018/g4/A3233", "cpsc_2018_extra/g1/Q0115"]` | `{"cpsc_2018/g4/A3233": ["270492004"], "cpsc_2018_extra/g1/Q0115": ["270492004", "164930006", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6676` | `["cpsc_2018/g7/A6676", "cpsc_2018_extra/g2/Q2055"]` | `{"cpsc_2018/g7/A6676": ["164889003"], "cpsc_2018_extra/g2/Q2055": ["195080001", "164867002", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1781` | `["cpsc_2018/g2/A1781", "cpsc_2018_extra/g1/Q0971"]` | `{"cpsc_2018/g2/A1781": ["164889003"], "cpsc_2018_extra/g1/Q0971": ["195080001"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:01370_hr` | `["ptb-xl/g1/HR00140", "ptb-xl/g2/HR01370"]` | `{"ptb-xl/g1/HR00140": ["164861001", "164873001", "426783006"], "ptb-xl/g2/HR01370": ["164873001", "426783006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1406` | `["cpsc_2018/g2/A1406", "cpsc_2018_extra/g1/Q0671"]` | `{"cpsc_2018/g2/A1406": ["164884008"], "cpsc_2018_extra/g1/Q0671": ["63593006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5006` | `["cpsc_2018/g6/A5006", "cpsc_2018_extra/g3/Q2906"]` | `{"cpsc_2018/g6/A5006": ["59118001"], "cpsc_2018_extra/g3/Q2906": ["713426002", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1521` | `["cpsc_2018/g2/A1521", "cpsc_2018_extra/g2/Q1146"]` | `{"cpsc_2018/g2/A1521": ["270492004"], "cpsc_2018_extra/g2/Q1146": ["270492004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0580` | `["cpsc_2018/g1/A0580", "cpsc_2018_extra/g2/Q1039"]` | `{"cpsc_2018/g1/A0580": ["429622005"], "cpsc_2018_extra/g2/Q1039": ["164930006", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1040` | `["cpsc_2018/g2/A1040", "cpsc_2018_extra/g1/Q0859"]` | `{"cpsc_2018/g2/A1040": ["164884008"], "cpsc_2018_extra/g1/Q0859": ["63593006", "164865005"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:03797_hr` | `["ptb-xl/g1/HR00458", "ptb-xl/g4/HR03797"]` | `{"ptb-xl/g1/HR00458": ["164934002", "426783006"], "ptb-xl/g4/HR03797": ["111975006", "426783006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4272` | `["cpsc_2018/g5/A4272", "cpsc_2018_extra/g2/Q1042"]` | `{"cpsc_2018/g5/A4272": ["164889003"], "cpsc_2018_extra/g2/Q1042": ["164867002", "164889003", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4233` | `["cpsc_2018/g5/A4233", "cpsc_2018_extra/g1/Q0483"]` | `{"cpsc_2018/g5/A4233": ["164931005"], "cpsc_2018_extra/g1/Q0483": ["164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0236` | `["cpsc_2018/g1/A0236", "cpsc_2018_extra/g2/Q2025"]` | `{"cpsc_2018/g1/A0236": ["270492004"], "cpsc_2018_extra/g2/Q2025": ["270492004", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0506` | `["cpsc_2018/g1/A0506", "cpsc_2018_extra/g1/Q0130"]` | `{"cpsc_2018/g1/A0506": ["164909002"], "cpsc_2018_extra/g1/Q0130": ["27885002", "251120003", "428750005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6137` | `["cpsc_2018/g7/A6137", "cpsc_2018_extra/g4/Q3517"]` | `{"cpsc_2018/g7/A6137": ["270492004"], "cpsc_2018_extra/g4/Q3517": ["270492004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0393` | `["cpsc_2018_extra/g1/Q0393", "cpsc_2018_extra/g1/Q0590"]` | `{"cpsc_2018_extra/g1/Q0393": ["270492004", "164861001", "428750005"], "cpsc_2018_extra/g1/Q0590": ["270492004", "164865005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4243` | `["cpsc_2018/g5/A4243", "cpsc_2018_extra/g3/Q2674"]` | `{"cpsc_2018/g5/A4243": ["59118001"], "cpsc_2018_extra/g3/Q2674": ["713426002", "713427006", "164867002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3180` | `["cpsc_2018/g4/A3180", "cpsc_2018_extra/g4/Q3356"]` | `{"cpsc_2018/g4/A3180": ["164889003"], "cpsc_2018_extra/g4/Q3356": ["164889003", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0055` | `["cpsc_2018/g1/A0055", "cpsc_2018_extra/g4/Q3343"]` | `{"cpsc_2018/g1/A0055": ["284470004"], "cpsc_2018_extra/g4/Q3343": ["284470004", "164873001", "428750005"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:02509_hr` | `["ptb-xl/g1/HR00141", "ptb-xl/g3/HR02509"]` | `{"ptb-xl/g1/HR00141": ["164934002", "270492004", "426783006"], "ptb-xl/g3/HR02509": ["270492004", "426783006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4539` | `["cpsc_2018/g5/A4539", "cpsc_2018_extra/g2/Q1714"]` | `{"cpsc_2018/g5/A4539": ["59118001"], "cpsc_2018_extra/g2/Q1714": ["713426002", "713427006", "164867002", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4680` | `["cpsc_2018/g5/A4680", "cpsc_2018_extra/g3/Q2481"]` | `{"cpsc_2018/g5/A4680": ["429622005"], "cpsc_2018_extra/g3/Q2481": ["284470004", "164867002", "429622005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2304` | `["cpsc_2018/g3/A2304", "cpsc_2018_extra/g2/Q1504"]` | `{"cpsc_2018/g3/A2304": ["164931005"], "cpsc_2018_extra/g2/Q1504": ["164931005", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0247` | `["cpsc_2018/g1/A0247", "cpsc_2018_extra/g1/Q0218"]` | `{"cpsc_2018/g1/A0247": ["164889003"], "cpsc_2018_extra/g1/Q0218": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2058` | `["cpsc_2018/g3/A2058", "cpsc_2018_extra/g2/Q1907"]` | `{"cpsc_2018/g3/A2058": ["164884008"], "cpsc_2018_extra/g2/Q1907": ["427172004", "413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5626` | `["cpsc_2018/g6/A5626", "cpsc_2018_extra/g1/Q0704"]` | `{"cpsc_2018/g6/A5626": ["164889003"], "cpsc_2018_extra/g1/Q0704": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:03796_hr` | `["ptb-xl/g4/HR03795", "ptb-xl/g4/HR03796"]` | `{"ptb-xl/g4/HR03795": ["164861001", "426783006"], "ptb-xl/g4/HR03796": ["164865005", "426783006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3951` | `["cpsc_2018/g4/A3951", "cpsc_2018_extra/g2/Q1197"]` | `{"cpsc_2018/g4/A3951": ["164889003"], "cpsc_2018_extra/g2/Q1197": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0178` | `["cpsc_2018/g1/A0178", "cpsc_2018_extra/g1/Q0948"]` | `{"cpsc_2018/g1/A0178": ["59118001"], "cpsc_2018_extra/g1/Q0948": ["713427006", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2952` | `["cpsc_2018/g3/A2952", "cpsc_2018_extra/g1/Q0214"]` | `{"cpsc_2018/g3/A2952": ["164889003"], "cpsc_2018_extra/g1/Q0214": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0641` | `["cpsc_2018/g1/A0641", "cpsc_2018_extra/g2/Q1275"]` | `{"cpsc_2018/g1/A0641": ["59118001"], "cpsc_2018_extra/g2/Q1275": ["713426002", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2526` | `["cpsc_2018/g3/A2526", "cpsc_2018_extra/g1/Q0040"]` | `{"cpsc_2018/g3/A2526": ["164884008"], "cpsc_2018_extra/g1/Q0040": ["284470004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5321` | `["cpsc_2018/g6/A5321", "cpsc_2018_extra/g1/Q0575"]` | `{"cpsc_2018/g6/A5321": ["59118001"], "cpsc_2018_extra/g1/Q0575": ["713427006", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4431` | `["cpsc_2018/g5/A4431", "cpsc_2018_extra/g2/Q1171"]` | `{"cpsc_2018/g5/A4431": ["59118001"], "cpsc_2018_extra/g2/Q1171": ["713426002", "195042002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1795` | `["cpsc_2018/g2/A1795", "cpsc_2018_extra/g1/Q0412"]` | `{"cpsc_2018/g2/A1795": ["164889003"], "cpsc_2018_extra/g1/Q0412": ["427172004", "164873001", "164867002", "164865005", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1064` | `["cpsc_2018/g2/A1064", "cpsc_2018_extra/g2/Q1945"]` | `{"cpsc_2018/g2/A1064": ["164884008"], "cpsc_2018_extra/g2/Q1945": ["427172004", "164865005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1391` | `["cpsc_2018/g2/A1391", "cpsc_2018_extra/g1/Q0388"]` | `{"cpsc_2018/g2/A1391": ["164889003"], "cpsc_2018_extra/g1/Q0388": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5938` | `["cpsc_2018/g6/A5938", "cpsc_2018_extra/g1/Q0406"]` | `{"cpsc_2018/g6/A5938": ["164909002"], "cpsc_2018_extra/g1/Q0406": ["251120003", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0652` | `["cpsc_2018/g1/A0652", "cpsc_2018_extra/g3/Q2555"]` | `{"cpsc_2018/g1/A0652": ["164931005"], "cpsc_2018_extra/g3/Q2555": ["164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0237` | `["cpsc_2018_extra/g1/Q0237", "cpsc_2018_extra/g2/Q1648"]` | `{"cpsc_2018_extra/g1/Q0237": ["27885002", "426995002", "428750005"], "cpsc_2018_extra/g2/Q1648": ["27885002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4599` | `["cpsc_2018/g5/A4599", "cpsc_2018_extra/g1/Q0074"]` | `{"cpsc_2018/g5/A4599": ["270492004"], "cpsc_2018_extra/g1/Q0074": ["270492004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5705` | `["cpsc_2018/g6/A5705", "cpsc_2018_extra/g1/Q0293"]` | `{"cpsc_2018/g6/A5705": ["164931005"], "cpsc_2018_extra/g1/Q0293": ["195060002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4559` | `["cpsc_2018/g5/A4559", "cpsc_2018_extra/g2/Q1622"]` | `{"cpsc_2018/g5/A4559": ["164889003"], "cpsc_2018_extra/g2/Q1622": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2849` | `["cpsc_2018/g3/A2849", "cpsc_2018_extra/g2/Q1371"]` | `{"cpsc_2018/g3/A2849": ["164889003"], "cpsc_2018_extra/g2/Q1371": ["427172004", "195080001", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3146` | `["cpsc_2018/g4/A3146", "cpsc_2018_extra/g1/Q0513"]` | `{"cpsc_2018/g4/A3146": ["59118001"], "cpsc_2018_extra/g1/Q0513": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4948` | `["cpsc_2018/g5/A4948", "cpsc_2018_extra/g2/Q1126"]` | `{"cpsc_2018/g5/A4948": ["164931005"], "cpsc_2018_extra/g2/Q1126": ["54329005", "164865005", "164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1923` | `["cpsc_2018/g2/A1923", "cpsc_2018_extra/g1/Q0023"]` | `{"cpsc_2018/g2/A1923": ["164931005"], "cpsc_2018_extra/g1/Q0023": ["164931005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1260` | `["cpsc_2018/g2/A1260", "cpsc_2018_extra/g1/Q0374"]` | `{"cpsc_2018/g2/A1260": ["164889003"], "cpsc_2018_extra/g1/Q0374": ["164867002", "164909002", "164889003"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:07783_hr` | `["ptb-xl/g8/HR07782", "ptb-xl/g8/HR07783"]` | `{"ptb-xl/g8/HR07782": ["10370003"], "ptb-xl/g8/HR07783": ["10370003", "164865005", "164884008", "445118002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6373` | `["cpsc_2018/g7/A6373", "cpsc_2018_extra/g1/Q0591"]` | `{"cpsc_2018/g7/A6373": ["164909002"], "cpsc_2018_extra/g1/Q0591": ["251120003", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0398` | `["cpsc_2018_extra/g1/Q0398", "cpsc_2018_extra/g4/Q3404"]` | `{"cpsc_2018_extra/g1/Q0398": ["164873001", "164867002", "164865005", "10370003", "428750005"], "cpsc_2018_extra/g4/Q3404": ["65778007", "164873001", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4472` | `["cpsc_2018/g5/A4472", "cpsc_2018_extra/g4/Q3168"]` | `{"cpsc_2018/g5/A4472": ["164931005"], "cpsc_2018_extra/g4/Q3168": ["164931005", "164890007"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2625` | `["cpsc_2018/g3/A2625", "cpsc_2018/g4/A3065", "cpsc_2018_extra/g2/Q1117"]` | `{"cpsc_2018/g3/A2625": ["164884008", "429622005"], "cpsc_2018/g4/A3065": ["164884008", "429622005"], "cpsc_2018_extra/g2/Q1117": ["427172004", "429622005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g3/Q2426` | `["cpsc_2018_extra/g3/Q2426", "cpsc_2018_extra/g4/Q3437"]` | `{"cpsc_2018_extra/g3/Q2426": ["164867002", "428750005"], "cpsc_2018_extra/g4/Q3437": ["164867002", "428750005", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1392` | `["cpsc_2018/g2/A1392", "cpsc_2018_extra/g2/Q1270"]` | `{"cpsc_2018/g2/A1392": ["59118001"], "cpsc_2018_extra/g2/Q1270": ["713427006", "164867002", "429622005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1236` | `["cpsc_2018/g2/A1236", "cpsc_2018/g2/A1666", "cpsc_2018/g4/A3595", "cpsc_2018_extra/g2/Q1489"]` | `{"cpsc_2018/g2/A1236": ["59118001", "284470004", "164931005"], "cpsc_2018/g2/A1666": ["59118001", "284470004", "164931005"], "cpsc_2018/g4/A3595": ["59118001", "284470004", "164931005"], "cpsc_2018_extra/g2/Q1489": ["713427006", "284470004"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0153` | `["cpsc_2018_extra/g1/Q0153", "cpsc_2018_extra/g2/Q1563"]` | `{"cpsc_2018_extra/g1/Q0153": ["164931005", "428750005"], "cpsc_2018_extra/g2/Q1563": ["164931005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2386` | `["cpsc_2018/g3/A2386", "cpsc_2018_extra/g1/Q0500"]` | `{"cpsc_2018/g3/A2386": ["284470004"], "cpsc_2018_extra/g1/Q0500": ["427172004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1427` | `["cpsc_2018/g2/A1427", "cpsc_2018_extra/g4/Q3195"]` | `{"cpsc_2018/g2/A1427": ["164889003"], "cpsc_2018_extra/g4/Q3195": ["164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1917` | `["cpsc_2018/g2/A1917", "cpsc_2018_extra/g2/Q1477"]` | `{"cpsc_2018/g2/A1917": ["164889003"], "cpsc_2018_extra/g2/Q1477": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5734` | `["cpsc_2018/g6/A5734", "cpsc_2018_extra/g1/Q0134"]` | `{"cpsc_2018/g6/A5734": ["164884008"], "cpsc_2018_extra/g1/Q0134": ["63593006", "428750005", "426627000"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:03799_hr` | `["ptb-xl/g4/HR03798", "ptb-xl/g4/HR03799"]` | `{"ptb-xl/g4/HR03798": ["426783006", "55930002"], "ptb-xl/g4/HR03799": ["164865005", "426783006", "55930002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3955` | `["cpsc_2018/g4/A3955", "cpsc_2018/g5/A4991", "cpsc_2018_extra/g4/Q3117"]` | `{"cpsc_2018/g4/A3955": ["164889003", "164884008"], "cpsc_2018/g5/A4991": ["164889003", "164884008"], "cpsc_2018_extra/g4/Q3117": ["63593006", "164909002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3230` | `["cpsc_2018/g4/A3230", "cpsc_2018_extra/g4/Q3355"]` | `{"cpsc_2018/g4/A3230": ["59118001"], "cpsc_2018_extra/g4/Q3355": ["713426002", "27885002", "713427006", "284470004"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5668` | `["cpsc_2018/g6/A5668", "cpsc_2018_extra/g2/Q1532"]` | `{"cpsc_2018/g6/A5668": ["164889003"], "cpsc_2018_extra/g2/Q1532": ["164909002", "164867002", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0310` | `["cpsc_2018_extra/g1/Q0310", "cpsc_2018_extra/g1/Q0578"]` | `{"cpsc_2018_extra/g1/Q0310": ["164867002"], "cpsc_2018_extra/g1/Q0578": ["164867002", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4525` | `["cpsc_2018/g5/A4525", "cpsc_2018_extra/g1/Q0973"]` | `{"cpsc_2018/g5/A4525": ["164884008"], "cpsc_2018_extra/g1/Q0973": ["63593006", "413844008", "164865005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2853` | `["cpsc_2018/g3/A2853", "cpsc_2018_extra/g2/Q1482"]` | `{"cpsc_2018/g3/A2853": ["59118001"], "cpsc_2018_extra/g2/Q1482": ["713426002", "713427006", "89792004", "164867002", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6150` | `["cpsc_2018/g7/A6150", "cpsc_2018_extra/g4/Q3405"]` | `{"cpsc_2018/g7/A6150": ["270492004"], "cpsc_2018_extra/g4/Q3405": ["270492004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2984` | `["cpsc_2018/g3/A2984", "cpsc_2018_extra/g2/Q1827"]` | `{"cpsc_2018/g3/A2984": ["164909002"], "cpsc_2018_extra/g2/Q1827": ["251120003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6171` | `["cpsc_2018/g7/A6171", "cpsc_2018_extra/g1/Q0778"]` | `{"cpsc_2018/g7/A6171": ["59118001"], "cpsc_2018_extra/g1/Q0778": ["713426002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5653` | `["cpsc_2018/g6/A5653", "cpsc_2018_extra/g3/Q2384"]` | `{"cpsc_2018/g6/A5653": ["284470004"], "cpsc_2018_extra/g3/Q2384": ["427172004", "54329005", "284470004", "164909002", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3104` | `["cpsc_2018/g4/A3104", "cpsc_2018_extra/g1/Q0309"]` | `{"cpsc_2018/g4/A3104": ["59118001"], "cpsc_2018_extra/g1/Q0309": ["713426002", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4324` | `["cpsc_2018/g5/A4324", "cpsc_2018_extra/g3/Q2256"]` | `{"cpsc_2018/g5/A4324": ["164931005"], "cpsc_2018_extra/g3/Q2256": ["427393009", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5352` | `["cpsc_2018/g6/A5352", "cpsc_2018_extra/g2/Q1232"]` | `{"cpsc_2018/g6/A5352": ["284470004"], "cpsc_2018_extra/g2/Q1232": ["284470004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0879` | `["cpsc_2018/g1/A0879", "cpsc_2018_extra/g2/Q1507"]` | `{"cpsc_2018/g1/A0879": ["164931005"], "cpsc_2018_extra/g2/Q1507": ["164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0787` | `["cpsc_2018/g1/A0787", "cpsc_2018_extra/g3/Q2835"]` | `{"cpsc_2018/g1/A0787": ["164884008"], "cpsc_2018_extra/g3/Q2835": ["427172004", "164867002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4928` | `["cpsc_2018/g5/A4928", "cpsc_2018_extra/g1/Q0173"]` | `{"cpsc_2018/g5/A4928": ["164889003"], "cpsc_2018_extra/g1/Q0173": ["164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1002` | `["cpsc_2018/g2/A1002", "cpsc_2018_extra/g4/Q3446"]` | `{"cpsc_2018/g2/A1002": ["164889003"], "cpsc_2018_extra/g4/Q3446": ["413844008", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0959` | `["cpsc_2018/g1/A0959", "cpsc_2018_extra/g3/Q2346"]` | `{"cpsc_2018/g1/A0959": ["270492004"], "cpsc_2018_extra/g3/Q2346": ["270492004", "427172004", "413844008"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2439` | `["cpsc_2018/g3/A2439", "cpsc_2018_extra/g1/Q0225"]` | `{"cpsc_2018/g3/A2439": ["164884008"], "cpsc_2018_extra/g1/Q0225": ["63593006", "164867002", "164861001", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6803` | `["cpsc_2018/g7/A6803", "cpsc_2018_extra/g1/Q0946"]` | `{"cpsc_2018/g7/A6803": ["164889003"], "cpsc_2018_extra/g1/Q0946": ["164867002", "164889003", "164861001"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:09822_hr` | `["ptb-xl/g10/HR09821", "ptb-xl/g10/HR09822"]` | `{"ptb-xl/g10/HR09821": ["164865005", "426783006"], "ptb-xl/g10/HR09822": ["164865005", "164884008", "270492004", "426783006"]}` | retain original annotations; no resolved labels |
| `ptbxl-local:03802_hr` | `["ptb-xl/g4/HR03800", "ptb-xl/g4/HR03801", "ptb-xl/g4/HR03802"]` | `{"ptb-xl/g4/HR03800": ["164861001", "164865005", "164873001", "698252002"], "ptb-xl/g4/HR03801": ["164865005", "698252002"], "ptb-xl/g4/HR03802": ["164865005", "270492004", "713427006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6482` | `["cpsc_2018/g7/A6482", "cpsc_2018_extra/g3/Q2586"]` | `{"cpsc_2018/g7/A6482": ["59118001"], "cpsc_2018_extra/g3/Q2586": ["713426002", "164861001", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2593` | `["cpsc_2018/g3/A2593", "cpsc_2018_extra/g2/Q2045"]` | `{"cpsc_2018/g3/A2593": ["284470004"], "cpsc_2018_extra/g2/Q2045": ["284470004", "164873001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5867` | `["cpsc_2018/g6/A5867", "cpsc_2018_extra/g3/Q2302"]` | `{"cpsc_2018/g6/A5867": ["164889003"], "cpsc_2018_extra/g3/Q2302": ["164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5909` | `["cpsc_2018/g6/A5909", "cpsc_2018_extra/g2/Q1304"]` | `{"cpsc_2018/g6/A5909": ["164889003"], "cpsc_2018_extra/g2/Q1304": ["164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3605` | `["cpsc_2018/g4/A3605", "cpsc_2018_extra/g3/Q2716"]` | `{"cpsc_2018/g4/A3605": ["284470004"], "cpsc_2018_extra/g3/Q2716": ["427172004", "164909002", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3702` | `["cpsc_2018/g4/A3702", "cpsc_2018_extra/g3/Q2962"]` | `{"cpsc_2018/g4/A3702": ["164889003"], "cpsc_2018_extra/g3/Q2962": ["413844008", "164867002", "164865005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2047` | `["cpsc_2018/g3/A2047", "cpsc_2018_extra/g2/Q1288"]` | `{"cpsc_2018/g3/A2047": ["59118001"], "cpsc_2018_extra/g2/Q1288": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g5/A4006` | `["cpsc_2018/g5/A4006", "cpsc_2018_extra/g2/Q1670"]` | `{"cpsc_2018/g5/A4006": ["59118001"], "cpsc_2018_extra/g2/Q1670": ["713427006", "164867002"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2084` | `["cpsc_2018/g3/A2084", "cpsc_2018_extra/g2/Q1434"]` | `{"cpsc_2018/g3/A2084": ["164889003"], "cpsc_2018_extra/g2/Q1434": ["164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5549` | `["cpsc_2018/g6/A5549", "cpsc_2018_extra/g2/Q1481"]` | `{"cpsc_2018/g6/A5549": ["59118001"], "cpsc_2018_extra/g2/Q1481": ["713427006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g1/Q0805` | `["cpsc_2018_extra/g1/Q0805", "cpsc_2018_extra/g3/Q2635"]` | `{"cpsc_2018_extra/g1/Q0805": ["164865005"], "cpsc_2018_extra/g3/Q2635": ["251120003", "164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2852` | `["cpsc_2018/g3/A2852", "cpsc_2018_extra/g4/Q3161"]` | `{"cpsc_2018/g3/A2852": ["164889003"], "cpsc_2018_extra/g4/Q3161": ["413844008", "164867002", "164865005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0417` | `["cpsc_2018/g1/A0417", "cpsc_2018_extra/g1/Q0666"]` | `{"cpsc_2018/g1/A0417": ["270492004"], "cpsc_2018_extra/g1/Q0666": ["270492004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2708` | `["cpsc_2018/g3/A2708", "cpsc_2018_extra/g3/Q2543"]` | `{"cpsc_2018/g3/A2708": ["164931005"], "cpsc_2018_extra/g3/Q2543": ["164867002", "164931005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3401` | `["cpsc_2018/g4/A3401", "cpsc_2018_extra/g2/Q1110"]` | `{"cpsc_2018/g4/A3401": ["164889003"], "cpsc_2018_extra/g2/Q1110": ["164873001", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0204` | `["cpsc_2018/g1/A0204", "cpsc_2018_extra/g2/Q1464"]` | `{"cpsc_2018/g1/A0204": ["164884008"], "cpsc_2018_extra/g2/Q1464": ["63593006", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0886` | `["cpsc_2018/g1/A0886", "cpsc_2018_extra/g3/Q2682"]` | `{"cpsc_2018/g1/A0886": ["59118001"], "cpsc_2018_extra/g3/Q2682": ["713426002", "195042002", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2470` | `["cpsc_2018/g3/A2470", "cpsc_2018_extra/g3/Q2574"]` | `{"cpsc_2018/g3/A2470": ["164884008"], "cpsc_2018_extra/g3/Q2574": ["63593006", "164873001", "428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3334` | `["cpsc_2018/g4/A3334", "cpsc_2018_extra/g3/Q2397"]` | `{"cpsc_2018/g4/A3334": ["270492004"], "cpsc_2018_extra/g3/Q2397": ["270492004", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2967` | `["cpsc_2018/g3/A2967", "cpsc_2018_extra/g2/Q1920"]` | `{"cpsc_2018/g3/A2967": ["164889003"], "cpsc_2018_extra/g2/Q1920": ["713426002", "713427006", "164867002", "164889003", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018_extra/g4/Q3169` | `["cpsc_2018_extra/g4/Q3169", "cpsc_2018_extra/g4/Q3240"]` | `{"cpsc_2018_extra/g4/Q3169": ["164867002", "428750005", "427084000"], "cpsc_2018_extra/g4/Q3240": ["428750005", "427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6867` | `["cpsc_2018/g7/A6867", "cpsc_2018_extra/g1/Q0195"]` | `{"cpsc_2018/g7/A6867": ["164889003"], "cpsc_2018_extra/g1/Q0195": ["164889003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5396` | `["cpsc_2018/g6/A5396", "cpsc_2018_extra/g1/Q0411"]` | `{"cpsc_2018/g6/A5396": ["164889003"], "cpsc_2018_extra/g1/Q0411": ["195080001", "164867002", "428750005", "164889003"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2135` | `["cpsc_2018/g3/A2135", "cpsc_2018_extra/g4/Q3561"]` | `{"cpsc_2018/g3/A2135": ["270492004"], "cpsc_2018_extra/g4/Q3561": ["427172004", "164865005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g6/A5595` | `["cpsc_2018/g6/A5595", "cpsc_2018_extra/g2/Q1785"]` | `{"cpsc_2018/g6/A5595": ["164889003"], "cpsc_2018_extra/g2/Q1785": ["164889003", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0385` | `["cpsc_2018/g1/A0385", "cpsc_2018/g6/A5643", "cpsc_2018_extra/g2/Q1305"]` | `{"cpsc_2018/g1/A0385": ["59118001", "284470004"], "cpsc_2018/g6/A5643": ["59118001", "284470004"], "cpsc_2018_extra/g2/Q1305": ["427084000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1156` | `["cpsc_2018/g2/A1156", "cpsc_2018_extra/g4/Q3263"]` | `{"cpsc_2018/g2/A1156": ["164889003"], "cpsc_2018_extra/g4/Q3263": ["164867002", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g7/A6540` | `["cpsc_2018/g7/A6540", "cpsc_2018_extra/g3/Q2611"]` | `{"cpsc_2018/g7/A6540": ["164884008"], "cpsc_2018_extra/g3/Q2611": ["427172004", "164861001", "428750005"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g1/A0428` | `["cpsc_2018/g1/A0428", "cpsc_2018_extra/g1/Q0660", "cpsc_2018_extra/g1/Q0673"]` | `{"cpsc_2018/g1/A0428": ["270492004"], "cpsc_2018_extra/g1/Q0660": ["270492004", "164867002", "164865005", "164861001", "426627000"], "cpsc_2018_extra/g1/Q0673": ["270492004", "164867002", "164865005", "164861001", "426627000"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g4/A3966` | `["cpsc_2018/g4/A3966", "cpsc_2018_extra/g3/Q2524"]` | `{"cpsc_2018/g4/A3966": ["59118001"], "cpsc_2018_extra/g3/Q2524": ["713426002", "164930006"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g2/A1325` | `["cpsc_2018/g2/A1325", "cpsc_2018_extra/g3/Q2813"]` | `{"cpsc_2018/g2/A1325": ["429622005"], "cpsc_2018_extra/g3/Q2813": ["429622005", "164861001"]}` | retain original annotations; no resolved labels |
| `challenge:cpsc_2018/g3/A2989` | `["cpsc_2018/g3/A2989", "cpsc_2018_extra/g4/Q3255"]` | `{"cpsc_2018/g3/A2989": ["59118001"], "cpsc_2018_extra/g4/Q3255": ["713427006", "164867002", "164930006"]}` | retain original annotations; no resolved labels |

Conflicting groups retain the original annotations and are excluded from
the modelling inventory until scientific review.  Labels are not unioned
or arbitrarily selected.

## 6. QC exclusions

| Canonical | Source | Status | Reason |
|---|---|---|---|
| `challenge:cpsc_2018/g1/A0009` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0010` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0034` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0055` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0061` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0093` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0101` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0147` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0178` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0204` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0205` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0227` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0236` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0244` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0245` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0247` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0261` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0328` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0385` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0417` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0421` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0428` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0469` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0504` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0506` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0580` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0601` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0619` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0630` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0633` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0641` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0652` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0697` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0700` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0720` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0767` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0787` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0791` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0840` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0865` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0879` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0886` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0887` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0920` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0922` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0953` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0959` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g1/A0978` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1002` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1033` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1040` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1041` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1048` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1064` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1086` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1098` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1107` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1120` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1123` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1156` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1196` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1225` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1236` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1260` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1275` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1290` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1291` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1322` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1325` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1342` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1345` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1391` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1392` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1398` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1406` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1409` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1417` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1427` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1476` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1503` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1504` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1516` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1521` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1564` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1575` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1598` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1626` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1648` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1657` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1677` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1737` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1757` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1779` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1781` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1793` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1795` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1796` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1802` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1839` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1854` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1856` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1917` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1923` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1944` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1958` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g2/A1991` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2047` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2058` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2084` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2111` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2135` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2156` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2198` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2213` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2216` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2230` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2237` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2304` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2307` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2315` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2367` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2386` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2439` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2470` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2474` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2504` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2515` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2526` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2536` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2551` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2558` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2593` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2625` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2652` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2659` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2681` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2708` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2729` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2747` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2756` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2790` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2800` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2844` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2849` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2851` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2852` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2853` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2903` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2952` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2967` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2984` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g3/A2989` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3074` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3075` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3096` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3104` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3118` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3146` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3163` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3180` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3183` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3192` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3197` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3200` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3210` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3222` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3230` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3233` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3268` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3270` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3334` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3346` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3397` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3401` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3420` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3432` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3433` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3437` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3524` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3533` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3551` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3562` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3605` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3628` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3639` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3685` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3701` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3702` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3734` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3746` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3768` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3844` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3853` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3910` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3917` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3931` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3946` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3951` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3955` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3966` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g4/A3985` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4006` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4018` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4049` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4062` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4079` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4123` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4194` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4201` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4210` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4233` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4243` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4272` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4324` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4348` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4410` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4431` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4455` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4472` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4476` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4524` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4525` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4539` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4559` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4595` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4599` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4610` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4680` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4688` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4715` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4718` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4734` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4740` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4894` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4904` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4922` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4928` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g5/A4948` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5005` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5006` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5023` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5054` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5067` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5071` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5092` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5159` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5162` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5230` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5254` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5255` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5295` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5321` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5352` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5396` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5408` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5439` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5462` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5549` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5595` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5611` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5626` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5629` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5641` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5648` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5653` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5668` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5673` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5681` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5705` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5734` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5774` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5776` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5828` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5837` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5867` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5877` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5884` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5909` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5929` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5938` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5946` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5957` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5961` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5973` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g6/A5979` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6018` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6060` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6069` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6137` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6150` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6171` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6191` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6210` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6213` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6222` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6247` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6279` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6338` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6345` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6373` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6424` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6457` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6475` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6482` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6530` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6540` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6554` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6581` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6609` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6613` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6648` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6662` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6676` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6728` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6757` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6803` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6867` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018/g7/A6869` | cpsc_2018 | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0051` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0083` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0153` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0188` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0198` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0237` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0270` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0310` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0393` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0398` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0686` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0805` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0836` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g1/Q0839` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g2/Q1170` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g2/Q1196` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g2/Q1617` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g2/Q1704` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g2/Q1876` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g3/Q2147` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g3/Q2176` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g3/Q2270` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g3/Q2426` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g3/Q2717` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:cpsc_2018_extra/g4/Q3169` | cpsc_2018_extra | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `challenge:georgia/g5/E04603` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:georgia/g7/E06072` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:georgia/g7/E06909` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:georgia/g8/E07675` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:georgia/g8/E07941` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:georgia/g9/E08321` | georgia | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:st_petersburg_incart/g1/I0002` | st_petersburg_incart | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `challenge:st_petersburg_incart/g1/I0069` | st_petersburg_incart | excluded_nonfinite | raw int16 -32768 sentinel maps to non-finite samples |
| `ptbxl-local:01370_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:01371_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:02509_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:03796_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:03797_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:03799_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:03802_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:07778_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:07780_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:07783_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:09822_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:09824_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:11816_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |
| `ptbxl-local:13803_hr` | ptb-xl | excluded_unresolved_conflict | duplicate signals carry conflicting diagnostic annotations |

## 7. Canonical mapping decisions

1. Exact signal identity is raw-int16 SHA-256; record names alone are never used.
2. If a duplicate group contains a Challenge PTB-XL record with an exact match
   to the local PTB-XL 1.0.3, the canonical identity is the original local
   PTB-XL record ID (`ptbxl-local:<record>`).
3. Otherwise the canonical record is the lowest source/group/record ID under
   the documented source order.
4. All original Challenge record IDs and source provenance are preserved in
   `record_mapping.parquet`.
5. Duplicate signals with conflicting labels are flagged, not resolved; they
   are excluded from the baseline modelling inventory.
6. Records with `-32768` sentinels (WFDB NaN) or an extreme rail fraction
   are excluded from the modelling inventory with reasons.
7. `split_group_id` is the PTB-XL patient ID when available, otherwise the
   canonical ID.  Any future split must group by this field so duplicates
   and patients cannot cross partitions.

## 8. Files

- `canonical_inventory.parquet` — one row per canonical recording
- `canonical_inventory.csv` — key columns
- `record_mapping.parquet` — all 43,101 Challenge records → canonical IDs
- `record_mapping.csv` — key columns
- `duplicate_groups.csv` — exact duplicate groups
- `annotation_conflicts.csv` — unresolved label conflicts
- `dedup_summary.json` — counts and verification
- `dedup_by_source.csv` — per-source counts
- `signal_qc.parquet` — per-record hash, sentinel and rail counts

## 9. Limitations

- The Challenge release has no patient IDs outside PTB-XL; `patient_id` is
  null for CPSC, Georgia, PTB and INCART.
- PTB and local PTB are source-level overlap, not exact raw-int16 identity
  (different gain, lead count and duration), so they are not merged here.
- Conflicting labels require cardiologist/scientific review.
- The modelling inventory excludes unresolved-conflict and non-finite records;
  this is a documented conservative choice, not a claim that those records
  are diagnostically invalid.
- Six Georgia records have only 2–33 sentinel samples; they were conservatively
  excluded rather than interpolated.  An explicit sentinel-replacement policy
  should be decided before a full training run.
