# Signage: all three sites, bilingual, with review status (P1 design)

This list is consolidated from §5 of `adnoc-zones.md`, `civildefence-zones.md` and `police-zones.md`. The site documents give the placement context; this file is what the **fluent Arabic reviewer** and the sign-texture generator work from.

**Review status.**
- **Every Arabic string here: needs fluent reviewer.** No Arabic text has been reviewed yet.
- Do not ship any sign texture before review.
- **ID-only** tags have no Arabic: equipment numbers, call signs, quiz references.

## 1. Rules

1. **Fictional only.**
   - No real agency names, crests, logos, liveries, plate formats or endorsements. No brand names on shopfronts; use generic trade words only.
   - Several **existing** in-scene graphics use real names (§4). Replacing them **needs the user's decision**.
2. **Functional texts are frozen.** The V8 plates and the quiz facts are part of the mission content and stay exactly as they are:
   - plate texts: 4.2 bar, P-203, T-101, R-01, H-3, AMBER, P-12, BLUE, B-02;
   - visual facts: the hydrant stays red, `VEHICLE-A01` stays blue, the generator lamp stays amber, `P-12` is on the patrol unit, `R-01` is near the rescue appliance cab, `T-101` is beside the tank stair.
3. **Layout.**
   - Arabic and English get equal visual weight. Arabic goes on the top line, or on the right half of side-by-side panels; English goes below or on the left.
   - The Arabic line uses Arabic-Indic digits (٠١٢٣٤٥٦٧٨٩). The English line and IDs use Western digits.
   - The reviewer should confirm this convention.
4. **Shaping.**
   - Arabic must be shaped and bidi-ordered by a real text engine. Never reverse it by hand, and never place isolated glyphs.
   - **Blender text objects do not shape Arabic, so never use them for Arabic.**
   - Verified available on this workstation: Python Pillow with **libraqm 0.10.3** and FriBiDi (`PIL.features`); `pango-view`; PyGObject Pango.
   - Proposed generator: Pillow with `ImageFont.Layout.RAQM`, `direction="rtl"`, `language="ar"`, rendering into sign-face textures (sRGB base colour plus a roughness/normal set for the material engineer).
   - Every string comes from one UTF-8 source file, which P2 creates in the pipeline, not in this design folder.
5. **Fonts.**
   - Arabic: an OFL Arabic font, **Noto Sans Arabic** for wayfinding or **Noto Kufi Arabic** for titles. It is fetched and recorded in `licences.md`.
   - Latin: Open Sans (already in the project, Apache 2.0) or Noto Sans.
   - The system KACST fonts are GPL-2. Avoid them for shipped textures unless the ledger accepts them.
6. **Pictograms** are redrawn in ISO-7010 style (prohibition red, mandatory blue, warning yellow, safe-condition green, fire red). No copied artwork.
7. **Legibility at the robot cameras.**
   - The PTZ is 1280 × 720 at 50° FOV, about 25.6 px/°. The surround is about 13 px/°. At least 12 px of cap height is needed to read text.
   - At 10 m that means Latin cap height ≥ **8 cm** (PTZ) or **16 cm** (surround).
   - Arabic line height is 1.2 × the Latin cap height, because Arabic at the same size reads smaller.
   - Text is baked at ≥ 1024 px/m on sign faces, ≥ 2048 px/m on tags read at close range.
8. **Reviewer proof sheet.** P2 renders all strings (§3 glossary) as one proof PNG at the final font and size. The reviewer marks each line OK or Fix. The status column here is updated from that sheet.

## 2. Phrase glossary (unique phrases for the reviewer)

Each unique phrase appears once, with the sign ids that use it. Correcting a phrase here fixes every sign that uses it.



| # | English | Arabic | Used by | Status |
|---|---|---|---|---|
| G01 | PROCESS AREA 4 | منطقة المعالجة ٤ | S-A01, S-A11 | needs fluent reviewer |
| G02 | SOUTH ACCESS | المدخل الجنوبي | S-A01 | needs fluent reviewer |
| G03 | PPE REQUIRED BEYOND THIS POINT | معدات الوقاية الشخصية إلزامية بعد هذه النقطة | S-A02 | needs fluent reviewer |
| G04 | NO SMOKING | ممنوع التدخين | S-A03, S-C17 | needs fluent reviewer |
| G05 | TRANSFER GALLERY B | ممر الأنابيب ب | S-A04, S-A11 | needs fluent reviewer |
| G06 | ASSEMBLY POINT A2 | نقطة التجمع A2 | S-A08 | needs fluent reviewer |
| G07 | ROBOT DOCK | محطة الروبوت | S-A09 | needs fluent reviewer |
| G08 | KEEP CLEAR | اترك المكان خالياً | S-A09, S-C04 | needs fluent reviewer |
| G09 | INSPECTION ROUTE | مسار الفحص | S-A10 | needs fluent reviewer |
| G10 | CONTROL ROOM | غرفة التحكم | S-A12 | needs fluent reviewer |
| G11 | AUTHORISED PERSONNEL ONLY | للمصرح لهم فقط | S-A13 | needs fluent reviewer |
| G12 | ADMINISTRATION | الإدارة | S-A14, S-C08 | needs fluent reviewer |
| G13 | RECEPTION | الاستقبال | S-A14, S-C08 | needs fluent reviewer |
| G14 | MAIN GATE | البوابة الرئيسية | S-A15 | needs fluent reviewer |
| G15 | GATE 1 | البوابة ١ | S-A15 | needs fluent reviewer |
| G16 | ALL VISITORS REPORT TO SECURITY | على جميع الزوار مراجعة الأمن | S-A16 | needs fluent reviewer |
| G17 | STOP | قف | S-A17, S-P07 | needs fluent reviewer |
| G18 | NO ENTRY WITHOUT PERMIT | ممنوع الدخول بدون تصريح | S-A18 | needs fluent reviewer |
| G19 | SUBSTATION | محطة كهرباء فرعية | S-A19 | needs fluent reviewer |
| G20 | DANGER – HIGH VOLTAGE | خطر – جهد عالٍ | S-A20 | needs fluent reviewer |
| G21 | WORKSHOP | الورشة | S-A21 | needs fluent reviewer |
| G22 | TANK FARM | منطقة الخزانات | S-A22 | needs fluent reviewer |
| G23 | FLARE AREA – NO ENTRY | منطقة الشعلة – ممنوع الدخول | S-A23 | needs fluent reviewer |
| G24 | STAFF PARKING | مواقف الموظفين | S-A24, S-C29 | needs fluent reviewer |
| G25 | SITE SPEED LIMIT 15 | حد السرعة في الموقع ١٥ | S-A25 | needs fluent reviewer |
| G26 | FIRE EXTINGUISHER | طفاية حريق | S-A26, S-C15 | needs fluent reviewer |
| G27 | EMERGENCY RESPONSE STATION 07 | محطة الاستجابة للطوارئ ٠٧ | S-C01, S-C02 | needs fluent reviewer |
| G28 | TRAINING DISTRICT | منطقة التدريب | S-C02 | needs fluent reviewer |
| G29 | APPLIANCE BAY 1 … 4 | موقف الآليات ١ … ٤ | S-C03 | needs fluent reviewer |
| G30 | APPLIANCES ONLY | للآليات فقط | S-C05 | needs fluent reviewer |
| G31 | EQUIPMENT STORE | مخزن المعدات | S-C06 | needs fluent reviewer |
| G32 | DRILL TOWER | برج التدريب | S-C07 | needs fluent reviewer |
| G33 | ENTRANCE | مدخل | S-C09 | needs fluent reviewer |
| G34 | EMERGENCY VEHICLE EXIT – KEEP CLEAR | مخرج آليات الطوارئ – اترك المكان خالياً | S-C10 | needs fluent reviewer |
| G35 | ASSEMBLY POINT | نقطة التجمع | S-C11 | needs fluent reviewer |
| G36 | FIRE EXIT | مخرج الطوارئ | S-C12 | needs fluent reviewer |
| G37 | FIRE DOOR – KEEP CLOSED | باب مقاوم للحريق – يبقى مغلقاً | S-C13 | needs fluent reviewer |
| G38 | FIRE HOSE REEL | بكرة خرطوم الحريق | S-C14 | needs fluent reviewer |
| G39 | ELECTRICAL PANEL – AUTHORISED PERSONNEL ONLY | لوحة كهربائية – للمصرح لهم فقط | S-C16 | needs fluent reviewer |
| G40 | STANDBY GENERATOR G-02 | مولد احتياطي G-02 | S-C18 | needs fluent reviewer |
| G41 | DANGER | خطر | S-C18 | needs fluent reviewer |
| G42 | MECHANICAL ROOM | غرفة المعدات الميكانيكية | S-C19 | needs fluent reviewer |
| G43 | ELECTRICAL ROOM | غرفة الكهرباء | S-C20 | needs fluent reviewer |
| G44 | FIRE PUMP ROOM | غرفة مضخات الحريق | S-C21 | needs fluent reviewer |
| G45 | WATER TANK | خزان المياه | S-C22 | needs fluent reviewer |
| G46 | UNDERGROUND PARKING | مواقف سيارات تحت الأرض | S-C23 | needs fluent reviewer |
| G47 | MAX HEADROOM 2.2 m | أقصى ارتفاع ٢٫٢ م | S-C24 | needs fluent reviewer |
| G48 | EXIT | مخرج | S-C25 | needs fluent reviewer |
| G49 | STAIRS | الدرج | S-C25 | needs fluent reviewer |
| G50 | LIFT | المصعد | S-C25 | needs fluent reviewer |
| G51 | NO PARKING – EMERGENCY EXIT | ممنوع الوقوف – مخرج طوارئ | S-C26 | needs fluent reviewer |
| G52 | BUS STOP | موقف الحافلات | S-C27, S-P10 | needs fluent reviewer |
| G53 | PHARMACY | صيدلية | S-C28, S-P17 | needs fluent reviewer |
| G54 | CAFÉ | مقهى | S-C28, S-P17 | needs fluent reviewer |
| G55 | BAKERY | مخبز | S-C28 | needs fluent reviewer |
| G56 | LAUNDRY | مغسلة | S-C28 | needs fluent reviewer |
| G57 | PUBLIC SAFETY CENTRE | مركز السلامة العامة | S-P01 | needs fluent reviewer |
| G58 | TRAFFIC OPERATIONS | عمليات المرور | S-P02 | needs fluent reviewer |
| G59 | PUBLIC ENTRANCE | مدخل الجمهور | S-P02 | needs fluent reviewer |
| G60 | AL WAHA STREET | شارع الواحة | S-P03, S-P04 | needs fluent reviewer |
| G61 | CIVIC CENTRE | المركز المدني | S-P03 | needs fluent reviewer |
| G62 | AL SAHIL AVENUE | شارع الساحل | S-P04 | needs fluent reviewer |
| G63 | CITY CENTRE ↑ | وسط المدينة ↑ | S-P05 | needs fluent reviewer |
| G64 | AL WAHA STREET ← → | شارع الواحة ← → | S-P05 | needs fluent reviewer |
| G65 | VISITORS – REPORT HERE | الزوار – يرجى المراجعة هنا | S-P06 | needs fluent reviewer |
| G66 | AUTHORISED VEHICLES ONLY | للمركبات المصرح لها فقط | S-P08 | needs fluent reviewer |
| G67 | NO ENTRY | ممنوع الدخول | S-P09 | needs fluent reviewer |
| G68 | EV CHARGING | شحن المركبات الكهربائية | S-P11 | needs fluent reviewer |
| G69 | MOBILITY POINT M4 | نقطة التنقل M4 | S-P12 | needs fluent reviewer |
| G70 | MOBILE INCIDENT OFFICE | مكتب الحوادث المتنقل | S-P13 | needs fluent reviewer |
| G71 | TRAFFIC PATROL 12 | الدورية المرورية ١٢ | S-P14 | needs fluent reviewer |
| G72 | INCIDENT AREA – DO NOT CROSS | منطقة حادث – ممنوع العبور | S-P15 | needs fluent reviewer |
| G73 | BUILDING 14 | مبنى ١٤ | S-P16 | needs fluent reviewer |
| G74 | SUPERMARKET | سوبرماركت | S-P17 | needs fluent reviewer |
| G75 | OPTICIAN | بصريات | S-P17 | needs fluent reviewer |
| G76 | PARKING | مواقف السيارات | S-P18 | needs fluent reviewer |
| G77 | GIVE WAY | أفسح الطريق | S-P20 | needs fluent reviewer |

The glossary holds 77 phrases.

**Points for the reviewer.** These are inconsistencies I noticed. They are not corrections.
- **Fire exit and emergency exit:** "مخرج الطوارئ" (G36, definite) and "مخرج طوارئ" (in G51) are both used. Choose one form.
- **Mobility point:** the existing atlas tile uses "مركز التنقل", while S-P12 proposes "نقطة التنقل". Choose one.
- **High voltage:** "جهد عالٍ" or the common Gulf signage form "ضغط عالي". Confirm which to use.
- **Keep clear:** check that "اترك المكان خالياً" is natural for a floor stencil and on the vehicle-exit sign.
- **Numerals:** confirm Arabic-Indic digits in the Arabic line: ٤ ١ ١٥ ٠٧ ٢٫٢ ١٢ ١٤.
- **Latin IDs inside Arabic text:** "G-02", "A2" and "M4" sit inside Arabic phrases. Confirm the bidi placement in the rendered proof.


## 3. All signs

There are 76 signs in total: 27 at ADNOC, 29 at Civil Defence and 20 at Police. Locations are scene coordinates (x, z). Mounting follows the site docs: on an existing object, on unreachable ground, or outside the NavMesh volume. **No new sign post stands on reachable ground.**

### 3.1 ADNOC

| Id | Location / mount | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-A01 | `PlantIDBoard` replacement (−4,−31), monument, same base | PROCESS AREA 4 · SOUTH ACCESS | منطقة المعالجة ٤ · المدخل الجنوبي | 4.8 × 3.35 | needs fluent reviewer |
| S-A02 | rear face of S-A01 | PPE REQUIRED BEYOND THIS POINT (helmet, glasses, safety shoes pictograms) | معدات الوقاية الشخصية إلزامية بعد هذه النقطة | 1.2 × 0.9 panel | needs fluent reviewer |
| S-A03 | S-A01 lower panel | NO SMOKING | ممنوع التدخين | 0.4 × 0.6 | needs fluent reviewer |
| S-A04 | rack P-203 column faces (−8,−24.4) and (8,−24.4) | TRANSFER GALLERY B | ممر الأنابيب ب | 1.2 × 0.4 | needs fluent reviewer |
| S-A05 | support stencil on P-203 (x ≈ 7.5) | P-203 | — (ID only) | 0.5 × 0.15 | ID only; must match the quiz |
| S-A06 | equipment tags: skid, pumps, exchanger, mast, dock | V-107 · P-14 · P-15 · E-08 · M-01 · D-01 | — (ID only) | 0.25 × 0.12 | ID only |
| S-A07 | tank shell beside the stair foot (≈ −30,−3) | T-101 | — (ID only) | 0.8 × 0.3 stencil + plate | ID only; must match the quiz |
| S-A08 | pole-mounted on `SolarMast` (−16,−30) and (14,−30) | ASSEMBLY POINT A2 | نقطة التجمع A2 | 0.6 × 0.9 | needs fluent reviewer |
| S-A09 | floor stencil next to `DOCK-D01` (yellow hatch) | ROBOT DOCK · KEEP CLEAR | محطة الروبوت · اترك المكان خالياً | 3.0 × 0.74 | needs fluent reviewer |
| S-A10 | `ProcessStencil` replacements (−11.5,−27.3), (−31,−10.8) | INSPECTION ROUTE | مسار الفحص | 3.0 × 0.74 | needs fluent reviewer |
| S-A11 | `AccessGantry` panel (2,7.2) | TRANSFER GALLERY B · PROCESS AREA 4 | ممر الأنابيب ب · منطقة المعالجة ٤ | 4.0 × 1.0 | needs fluent reviewer |
| S-A12 | `ControlGallery` fascia (plaza side) | CONTROL ROOM | غرفة التحكم | letters 0.45 high, 3.5 m long | needs fluent reviewer |
| S-A13 | `ControlGallery` door | AUTHORISED PERSONNEL ONLY | للمصرح لهم فقط | 0.4 × 0.3 | needs fluent reviewer |
| S-A14 | `OperationsWing` entrance canopy | ADMINISTRATION · RECEPTION | الإدارة · الاستقبال | 3.0 × 0.5 | needs fluent reviewer |
| S-A15 | gatehouse A-10, facing east | MAIN GATE · GATE 1 | البوابة الرئيسية · البوابة ١ | 3.0 × 1.0 | needs fluent reviewer |
| S-A16 | gatehouse A-10 | ALL VISITORS REPORT TO SECURITY | على جميع الزوار مراجعة الأمن | 1.5 × 0.6 | needs fluent reviewer |
| S-A17 | boom barriers A-10 | STOP | قف | Ø0.75 octagon | needs fluent reviewer |
| S-A18 | perimeter fence, every 50 m | NO ENTRY WITHOUT PERMIT | ممنوع الدخول بدون تصريح | 0.6 × 0.4 | needs fluent reviewer |
| S-A19 | substation gate A-12 | SUBSTATION | محطة كهرباء فرعية | 1.2 × 0.4 | needs fluent reviewer |
| S-A20 | substation fence | DANGER – HIGH VOLTAGE | خطر – جهد عالٍ | 0.4 × 0.6 | needs fluent reviewer |
| S-A21 | maintenance shed (65,2) | WORKSHOP | الورشة | letters 0.5 high | needs fluent reviewer |
| S-A22 | rack and gantry facing the tank areas (north plots) | TANK FARM | منطقة الخزانات | 1.2 × 0.4 | needs fluent reviewer |
| S-A23 | around the flare (40,93), r ≈ 15 m | FLARE AREA – NO ENTRY | منطقة الشعلة – ممنوع الدخول | 0.6 × 0.4 | needs fluent reviewer |
| S-A24 | car park A-13 | STAFF PARKING | مواقف الموظفين | 1.2 × 0.4 | needs fluent reviewer |
| S-A25 | `SolarMast` poles on the spine road | SITE SPEED LIMIT 15 | حد السرعة في الموقع ١٥ | Ø0.6 + plate 0.6 × 0.2 | needs fluent reviewer |
| S-A26 | rack columns, every second bent | FIRE EXTINGUISHER | طفاية حريق | 0.2 × 0.3 | needs fluent reviewer |
| S-A27 | pipe markers on rack lines and risers | service code + flow arrow (e.g. "PW-201 →") | — (code only) | band 0.3 | ID only |

### 3.2 Civil Defence

| Id | Location / mount | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-C01 | hall fascia (`RescueHallCrest` replacement), centre (−11, 18.5, h ≈ 8) | EMERGENCY RESPONSE STATION 07 | محطة الاستجابة للطوارئ ٠٧ | 6.0 × 1.2 | needs fluent reviewer; **replaces a real-agency name, needs your decision** |
| S-C02 | `StationIDBoard` replacement (−31,−15), monument | EMERGENCY RESPONSE STATION 07 · TRAINING DISTRICT | محطة الاستجابة للطوارئ ٠٧ · منطقة التدريب | 4.8 × 3.35 | needs fluent reviewer |
| S-C03 | above each bay (x ≈ −25, −16, −6, 3; z 18; h 5.5) | APPLIANCE BAY 1 … 4 | موقف الآليات ١ … ٤ | 1.4 × 0.5 each | needs fluent reviewer |
| S-C04 | floor stencils at the bay fronts (`BayApronStencil` ×4, z 11) | KEEP CLEAR | اترك المكان خالياً | 3.0 × 0.74 | needs fluent reviewer |
| S-C05 | floor stencil (`ApronClearStencil` (11,9.5)) | APPLIANCES ONLY | للآليات فقط | 3.0 × 0.74 | needs fluent reviewer |
| S-C06 | `EquipmentAnnex` fascia | EQUIPMENT STORE | مخزن المعدات | 2.4 × 0.5 | needs fluent reviewer |
| S-C07 | `TOWER-T2` face (south) | DRILL TOWER | برج التدريب | 2.4 × 0.6 | needs fluent reviewer |
| S-C08 | `OperationsWing` entrance canopy | RECEPTION · ADMINISTRATION | الاستقبال · الإدارة | 3.0 × 0.5 | needs fluent reviewer |
| S-C09 | entrance canopy C-03 | ENTRANCE | مدخل | 1.2 × 0.4 | needs fluent reviewer |
| S-C10 | vehicle exit (south kerb line, x −30..8), on the boundary wall end piers | EMERGENCY VEHICLE EXIT – KEEP CLEAR | مخرج آليات الطوارئ – اترك المكان خالياً | 2.0 × 0.6 ×2 | needs fluent reviewer |
| S-C11 | pole-mounted on `SolarMast` (−37,−14) | ASSEMBLY POINT | نقطة التجمع | 0.6 × 0.9 | needs fluent reviewer |
| S-C12 | rear-wall doors in the bays (C-01) | FIRE EXIT | مخرج الطوارئ | 0.4 × 0.2 (illuminated) | needs fluent reviewer |
| S-C13 | fire doors (C-01) | FIRE DOOR – KEEP CLOSED | باب مقاوم للحريق – يبقى مغلقاً | 0.3 × 0.2 | needs fluent reviewer |
| S-C14 | hose reel cabinets | FIRE HOSE REEL | بكرة خرطوم الحريق | 0.3 × 0.2 | needs fluent reviewer |
| S-C15 | beside cabinets and doors | FIRE EXTINGUISHER | طفاية حريق | 0.2 × 0.3 | needs fluent reviewer |
| S-C16 | electrical panel (C-01) | ELECTRICAL PANEL – AUTHORISED PERSONNEL ONLY | لوحة كهربائية – للمصرح لهم فقط | 0.3 × 0.2 | needs fluent reviewer |
| S-C17 | in the bays (wall) | NO SMOKING | ممنوع التدخين | 0.4 × 0.6 | needs fluent reviewer |
| S-C18 | generator G-02 enclosure, east end | STANDBY GENERATOR G-02 · DANGER | مولد احتياطي G-02 · خطر | 0.6 × 0.3 | needs fluent reviewer |
| S-C19 | MEP building C-06 doors | MECHANICAL ROOM | غرفة المعدات الميكانيكية | 0.6 × 0.2 | needs fluent reviewer |
| S-C20 | MEP building C-06 | ELECTRICAL ROOM | غرفة الكهرباء | 0.6 × 0.2 | needs fluent reviewer |
| S-C21 | MEP building C-06 | FIRE PUMP ROOM | غرفة مضخات الحريق | 0.6 × 0.2 | needs fluent reviewer |
| S-C22 | water tanks C-06 | WATER TANK | خزان المياه | 0.6 × 0.2 | needs fluent reviewer |
| S-C23 | parking portal C-05 | UNDERGROUND PARKING | مواقف سيارات تحت الأرض | 3.0 × 0.6 | needs fluent reviewer |
| S-C24 | portal headroom bar C-05 | MAX HEADROOM 2.2 m | أقصى ارتفاع ٢٫٢ م | 2.0 × 0.3 | needs fluent reviewer |
| S-C25 | stair kiosk C-05 | EXIT · STAIRS · LIFT | مخرج · الدرج · المصعد | 0.9 × 0.3 | needs fluent reviewer |
| S-C26 | south street, in front of the station | NO PARKING – EMERGENCY EXIT | ممنوع الوقوف – مخرج طوارئ | 0.6 × 0.4 | needs fluent reviewer |
| S-C27 | bus shelter C-07 | BUS STOP | موقف الحافلات | 1.2 × 0.3 | needs fluent reviewer |
| S-C28 | commercial frontage (building zone) | PHARMACY · CAFÉ · BAKERY · LAUNDRY (generic, no brands) | صيدلية · مقهى · مخبز · مغسلة | fascia 3.0 × 0.6 each | needs fluent reviewer |
| S-C29 | parking C-08 | STAFF PARKING | مواقف الموظفين | 1.2 × 0.4 | needs fluent reviewer |

### 3.3 Police

| Id | Location / mount | English | Arabic | Size m | Status |
|---|---|---|---|---|---|
| S-P01 | HQ fascia, boulevard side (x −15, z −8, h 7) | PUBLIC SAFETY CENTRE | مركز السلامة العامة | 6.0 × 1.0 | needs fluent reviewer; **replaces a real-place prefix, needs your decision** |
| S-P02 | HQ entrance canopy | TRAFFIC OPERATIONS · PUBLIC ENTRANCE | عمليات المرور · مدخل الجمهور | 3.0 × 0.6 | needs fluent reviewer |
| S-P03 | `TrafficIDBoard` replacement (15.5, 25), street-name monument facing the east–west street | AL WAHA STREET · CIVIC CENTRE | شارع الواحة · المركز المدني | 4.8 × 3.35 | needs fluent reviewer |
| S-P04 | street-name plates on the `Signal` poles (6.7,7.7), (−6.7,24.3) | AL SAHIL AVENUE / AL WAHA STREET | شارع الساحل / شارع الواحة | 1.2 × 0.3 each | needs fluent reviewer |
| S-P05 | overhead gantry P-06 (z 70), northbound | CITY CENTRE ↑ · AL WAHA STREET ← → | وسط المدينة ↑ · شارع الواحة ← → | 6.0 × 2.0 | needs fluent reviewer |
| S-P06 | checkpoint booth P-02 | VISITORS – REPORT HERE | الزوار – يرجى المراجعة هنا | 1.2 × 0.4 | needs fluent reviewer |
| S-P07 | boom gate P-02 | STOP | قف | Ø0.75 octagon | needs fluent reviewer |
| S-P08 | compound gate P-02 | AUTHORISED VEHICLES ONLY | للمركبات المصرح لها فقط | 0.9 × 0.6 | needs fluent reviewer |
| S-P09 | compound exit P-02 | NO ENTRY | ممنوع الدخول | Ø0.75 (regulatory) + plate | needs fluent reviewer |
| S-P10 | bus shelters P-04 | BUS STOP | موقف الحافلات | 1.2 × 0.3 | needs fluent reviewer |
| S-P11 | EV chargers (CHARGE-E3, 2 others) | EV CHARGING | شحن المركبات الكهربائية | 0.6 × 0.2 | needs fluent reviewer |
| S-P12 | `MobilityPavilion` fascia | MOBILITY POINT M4 | نقطة التنقل M4 | 3.0 × 0.5 | needs fluent reviewer (the existing tile uses "مركز التنقل"; choose one) |
| S-P13 | `VAN-C1` side | MOBILE INCIDENT OFFICE | مكتب الحوادث المتنقل | 2.0 × 0.4 | needs fluent reviewer |
| S-P14 | `PATROL-UNIT-01` livery | TRAFFIC PATROL 12 | الدورية المرورية ١٢ | doors 1.4 × 0.3 | needs fluent reviewer; **P-12 must match the quiz** |
| S-P15 | barricades and barrier boards (incident) | INCIDENT AREA – DO NOT CROSS | منطقة حادث – ممنوع العبور | 1.2 × 0.3 | needs fluent reviewer |
| S-P16 | building entrances (each block) | BUILDING 14 (numbers vary) | مبنى ١٤ | 0.6 × 0.3 | needs fluent reviewer |
| S-P17 | retail fascias (ground-floor frontage) | PHARMACY · CAFÉ · SUPERMARKET · OPTICIAN (generic, no brands) | صيدلية · مقهى · سوبرماركت · بصريات | 3.0 × 0.6 each | needs fluent reviewer |
| S-P18 | parking behind blocks (P-07) | PARKING | مواقف السيارات | 0.6 × 0.6 (P symbol + text) | needs fluent reviewer |
| S-P19 | crossings | pedestrian-crossing symbol signs (no text) | — | 0.6 × 0.6 | symbol only |
| S-P20 | junction approaches | GIVE WAY (inverted triangle) | أفسح الطريق | 0.9 triangle | needs fluent reviewer |

## 4. Existing in-scene texts

These are found in `ShowcaseV8/Surfaces/GraphicsAtlas.jpg`, `PlantID.jpg`, `StationID.jpg`, `TrafficID.jpg`, `TowerID.jpg`, `PoliceID.jpg` and `AssetID.jpg`. The owner of each atlas tile is inferred from the materials of the meshes that use it; P2 confirms by UV inspection.

| Texture / tile | Current text | Seen on | Issue | Proposal | Decision |
|---|---|---|---|---|---|
| GraphicsAtlas: site crest, ADNOC | "ADNOC · عمليات المصفاة · Process operations 04" | `ControlGallery` or `CompressionModule` | real company name | "PROCESS OPERATIONS · UNIT 04 / عمليات المعالجة · الوحدة ٠٤" | **needs user decision** |
| GraphicsAtlas: site crest, CD | "ABU DHABI · Civil Defence · الدفاع المدني · 07" | `RescueHallCrest` | real agency name | S-C01 "EMERGENCY RESPONSE STATION 07 / محطة الاستجابة للطوارئ ٠٧" | **needs user decision** |
| GraphicsAtlas: appliance band | "الدفاع المدني · FIRE & RESCUE · 01" | `RescueApplianceMarkings` | real agency name | "FIRE & RESCUE 01 / إطفاء وإنقاذ ٠١" on the new appliance livery | **needs user decision** |
| GraphicsAtlas: police crest | "ABU DHABI · عمليات المرور · Traffic operations 12" | `VAN-C1` or `MobilityPavilion` | real place and agency style | "TRAFFIC OPERATIONS 12 / عمليات المرور ١٢" (no place name) | **needs user decision** |
| GraphicsAtlas: console headers | "PROCESS OPERATIONS · Field inspection", "CIVIL DEFENCE · Rescue readiness", "TRAFFIC OPERATIONS · Incident survey" | consoles (V8 contract objects) | "CIVIL DEFENCE" is an agency name | keep (consoles are kept); optionally "EMERGENCY RESPONSE" | **needs user decision** |
| GraphicsAtlas: patrol band | "الدورية المرورية · TRAFFIC PATROL · 12" | `PatrolDoorGraphics` | generic; must keep **12** (P-12) | S-P14 | review only |
| GraphicsAtlas: mobility | "AL SAHIL AVENUE · مركز التنقل · Mobility point · M4" | `MobilityPavilion` | fictional | S-P12 | review only |
| GraphicsAtlas: transfer gallery | "P-203 · ممر الأنابيب · Transfer gallery · B" | `AccessGantry` | fictional | S-A04 / S-A11 | review only |
| GraphicsAtlas: equipment bay | "APPARATUS SUPPORT · معدات الإنقاذ · Equipment bay · 02" | `EquipmentAnnex` | fictional | S-C06 | review only |
| GraphicsAtlas: floor stencils | "KEEP CLEAR", "APPLIANCES ONLY", "INSPECTION / 04" (English only) | stencils | no Arabic | S-A10, S-C04, S-C05 | review only |
| `PlantID.jpg` | "PROCESS OPERATIONS / UNIT 04 · FRACTIONATION · FIELD OPERATIONS / SOUTH ACCESS" (English only) | `PlantIDBoard` | no Arabic | S-A01 | review only |
| `StationID.jpg` | "CIVIL DEFENCE / TRAINING DISTRICT · RESCUE STATION 04 · APPARATUS HALL / OPERATIONS" | `StationIDBoard` | agency name; station number 04 conflicts with the crest's 07 | S-C02 (unified on 07) | **needs user decision** |
| `TowerID.jpg` | "FIRE & RESCUE / TRAINING · DRILL TOWER · EXERCISE GROUND / SECTOR B" | `TOWER-T2` | no Arabic | S-C07 | review only |
| `TrafficID.jpg` | "MUNICIPAL ROADS / DISTRICT 04 · AL SAHIL AVENUE · CIVIC CENTRE / EASTBOUND" | `TrafficIDBoard` | no Arabic | S-P03 | review only |
| `PoliceID.jpg` | "ABU DHABI / TRAINING DISTRICT · TRAFFIC OPERATIONS · PATROL SERVICES / PUBLIC ENTRANCE" | `CivicHeadquarters` | place-name prefix | S-P01, S-P02 | **needs user decision** |
| `AssetID.jpg` | "PROCESS / DISTILLATION · C-204 · FRACTIONATION / TRAINING" | `Fractionator` | fictional | keep as an ID plate | — |
| GraphicsAtlas: quiz cards | 4.2 bar, P-203, T-101, R-01, H-3, AMBER, P-12, BLUE, B-02 (with headers) | V8 plates | **frozen** (mission content) | unchanged | — |

## 5. Production checklist (P2/P4, not done in P1)

1. Put all strings in one UTF-8 source file with ids S-xxx and G-xx.
2. Render the proof sheet (Pillow + RAQM) and send it to the **fluent reviewer**.
3. Correct the strings and re-render. Record the reviewer's name and date in `progress.md`, without personal contact details.
4. Bake the sign faces (sRGB) and their roughness/normal; map them in Blender (meshes) and Unity (materials). Arabic is never typed into Blender.
5. Check readability in an actual Unity capture and in a browser capture at the intended inspection distance (rule 7). Log any failures in `defects.md`.

## 6. Status: sign-texture pipeline (P2, 2026-11-28)

- **Rendered, not reviewed.** `RemasterPipeline/signs/` is the pipeline: `build_strings.py` parses §1.2, §2, §3 and §4 of this file into `strings.json`, the single UTF-8 source. `render_signs.py` renders. `check_signs.py` runs the self-checks, all of which pass, including a byte-identical re-render.
- **Outputs.** `RemasterPipeline/out/signs/` holds 93 faces for all 76 signs. Multi-face signs: S-A06 has 6 tags, S-A25 a disc and a plate, S-C03 four bays, S-C28 and S-P17 four shops each, S-P04 two plates, S-P09 a disc and a plate. The folder also has `manifest.json`, `contact_sheet.jpg`, and **`proof_sheet_ar.png` / `.pdf`**: 84 rows (77 phrases, 5 derived strings, the 2 §2 alternatives) with empty OK / Fix boxes, for the fluent reviewer.
- **Not rendered.** The §4 real-name graphics and replacement proposals (pending your decision) are not rendered. Neither is the "+ plate" of S-A07, read as the existing frozen `TankTag`.
- **Integration gate.** S-C01, S-C02, S-P01 and S-P02 replace real-name graphics. Integrate them only after the user's decision.
- **Fonts.** Arabic uses Noto Sans Arabic Bold 2.013 on signs and Noto Kufi Arabic Bold 2.110 on titles (OFL 1.1). Latin uses DejaVu Sans Bold. See `licences.md`.
- **Legibility (rule 7).** After the V-049 re-render (one phrase per column on multi-phrase panels), 44 faces meet a Latin cap ≥ 8 cm. 47 are below; most are close-range safety, door and ID signs at their spec sizes, flagged per face in the JSON with the maximum PTZ reading distance.
- **Reviewer additions.**
  - In G63 / G64 the arrows are neutral characters, so the right-to-left line shows "← →" as "→ ←" (arrows facing inward). Decide whether to keep, swap the order in the Arabic source, or draw the arrows as graphics.
  - The proof shows bidi placement of A2, G-02 and M4 as correct.
- Status column above: unchanged ("needs fluent reviewer") until the proof sheet comes back.
