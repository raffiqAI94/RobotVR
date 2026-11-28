# UAE art direction and world design

## Visual target
A well-maintained, contemporary Abu Dhabi environment with the observational credibility of architectural photography. The objective is **natural** light, scale, functional architecture and close-up detail, not oversaturated futuristic spectacle. Treat all three worlds as fictional, not replicas. No exact geographic mapping is possible without survey data. Do not infer or recreate actual restricted site layouts.

## Regional palette and composition
Use sand/beige/cream concrete and stone, pale render, muted grey metal, dark asphalt, white/neutral road paint, warm interlocking pavers, tinted or low-reflectivity glass, muted green regional plants. Vary tone by building, age, sun exposure, dirt and material; do not make everything beige. Design contemporary facades with recesses, realistic mullions, shading fins, covered entrances, roof HVAC screens, parapets and occasional geometric screening. Avoid kitschy ornaments and generic US/European street motifs. Use functioning service areas, maintenance access, road edges, lighting and utility infrastructure. Ground each asset with a foundation, mounting, supports or plausible contact shadow.

## Roads and terrain
Model continuous carriageways and lane markings, junctions, service lanes, realistic sidewalks, curb ramps, accessible crossings, paver joints, drainage grates, manholes, bollards and parking. Example fictional dimensions for initial blockout only: ordinary traffic lane 3.0–3.7 m; sidewalk 1.8–3 m or wider where needed; curb ~0.15 m; commercial storey ~3.5–4.5 m. These are design starting points, **not UAE compliance requirements**. Check against existing route scale and applicable real requirements if making compliance claims. Keep walkways and robot clearances; don't add collision objects in approved paths. Add fine asphalt aggregate, repaired patches, sand along edges, tire wear sparingly and subtle joint dirt. Use terrain layers and distant geometry rather than an exposed plane edge or abrupt skybox horizon.

## Vegetation and climate
Use date palms, ghaf/acacia-inspired trees, sparse desert shrubs and irrigated landscape beds where appropriate. Model trunk and frond variants, believable shadows, irrigation edges and organic placement; no wind animation for the base static world. Avoid lush temperate forests and random dense grass. Dust and subtle haze are appropriate; keep visibility clear for inspection. Use local latitude approximately 24.5°N for a representative Abu Dhabi daylight simulation. Choose an explicit date/time for sun angle or use a documented artistic approximation; no need to fetch weather. Main profile: clean afternoon/daytime with natural exposure. Optional dawn/night are secondary; separate bakes or compatible lighting strategy.

## Arabic and English
Use paired legible text, e.g. مخرج / EXIT, مدخل / ENTRANCE, غرفة التحكم / CONTROL ROOM, مواقف السيارات / PARKING, ممنوع الدخول / NO ENTRY. Have a fluent reviewer confirm wording, proper Arabic shaping/bidi and font coverage; do not reverse Arabic manually or display isolated glyphs. Bake sign textures with an approved local shaping-capable renderer or use a tested Unity RTL text solution. Avoid real agency logos, plates, identifiers or endorsement without authorization. Use fictional names/IDs. Text must remain readable in browser captures and at intended inspection distances.

## Scene coherence
- ADNOC-inspired: logical process/utility connections, equipment foundations, pipe supports, walkways, safety access, service roads and industrial horizon. Engineering plausibility is visual, not a process design certified for operation.
- Civil Defence: connected exterior, garage, reception and in-scope interiors, stairs, vehicle circulation, mechanical services and emergency routes. Doors meet rooms; HVAC and sprinkler networks run to plausible endpoints.
- Police-inspired: connected UAE street district, fictional public safety campus, generic checkpoint, retail/residential facades, landscaping and city context. No sensitive operational details.

## Camera design
Keep human-eye view around 1.6–1.75 m only if consistent with project; retain actual calibrated robot camera height and FOV. Include ground-level wide, close inspection, interior, transition and robot views. No reliance on cinematic DOF or high-angle renders to hide defects. Detail should survive both a 100% crop and the streamed image. All example dimensions are adjustable; source scene transforms take precedence.
