#if UNITY_EDITOR
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using Tatweer.XR;

// Tatweer XR: deterministic, royalty-free 3D environment upgrade.
// This generates original geometry and uses bundled original albedo textures.
// All faults, evidence and emergencies are SIMULATED. Physical robot output unchanged/disabled.
public static class GenerateThreeScenarios
{
    private const string ROOT = "Assets/TatweerXR";
    private static readonly Dictionary<string,Material> mats = new Dictionary<string,Material>();
    private static Transform group;
    private static System.Random rng;
    private static string activeScenario;

    static Material Mat(string name, Color tint, string tex = null, float smooth = .22f, float metallic = 0f, float tileX = 1f, float tileY = 1f, bool emission = false)
    {
        if (mats.TryGetValue(name, out Material cached) && cached != null) return cached;
        string path = ROOT + "/Materials";
        if (!AssetDatabase.IsValidFolder(path)) AssetDatabase.CreateFolder(ROOT, "Materials");
        string full = path + "/V2_" + name + ".mat";
        Material mat = AssetDatabase.LoadAssetAtPath<Material>(full);
        if (mat == null)
        {
            Shader shader = Shader.Find("Universal Render Pipeline/Lit");
            if (shader == null) shader = Shader.Find("Standard");
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat, full);
        }
        if (mat.HasProperty("_BaseColor")) mat.SetColor("_BaseColor", tint);
        if (mat.HasProperty("_Color")) mat.SetColor("_Color", tint);
        if (mat.HasProperty("_Smoothness")) mat.SetFloat("_Smoothness", smooth);
        if (mat.HasProperty("_Metallic")) mat.SetFloat("_Metallic", metallic);
        if (!string.IsNullOrEmpty(tex))
        {
            Texture2D img = AssetDatabase.LoadAssetAtPath<Texture2D>(ROOT + "/Textures/" + tex + ".png");
            if (img != null)
            {
                if (mat.HasProperty("_BaseMap"))
                {
                    mat.SetTexture("_BaseMap", img);
                    mat.SetTextureScale("_BaseMap", new Vector2(tileX,tileY));
                }
                else if (mat.HasProperty("_MainTex"))
                {
                    mat.SetTexture("_MainTex", img);
                    mat.SetTextureScale("_MainTex", new Vector2(tileX,tileY));
                }
                Texture2D normal = AssetDatabase.LoadAssetAtPath<Texture2D>(ROOT + "/Textures/" + tex + "_normal.png");
                if (normal != null && mat.HasProperty("_BumpMap"))
                {
                    mat.SetTexture("_BumpMap", normal);
                    if (mat.HasProperty("_BumpScale")) mat.SetFloat("_BumpScale", .55f);
                    mat.EnableKeyword("_NORMALMAP");
                }
            }
        }
        if (emission)
        {
            mat.EnableKeyword("_EMISSION");
            if (mat.HasProperty("_EmissionColor")) mat.SetColor("_EmissionColor", tint * 1.6f);
        }
        mat.enableInstancing = true;
        EditorUtility.SetDirty(mat);
        mats[name] = mat;
        return mat;
    }

    static Transform Group(string name)
    {
        GameObject o = new GameObject(name);
        return o.transform;
    }
    static GameObject Primitive(PrimitiveType type, string name, Vector3 pos, Vector3 size, Material material, bool solid = false, Transform parent = null)
    {
        var go = GameObject.CreatePrimitive(type);
        go.name = name;
        go.transform.position = pos;
        go.transform.localScale = size;
        go.transform.SetParent(parent == null ? group : parent, true);
        Renderer r = go.GetComponent<Renderer>();
        if (r != null) r.sharedMaterial = material;
        if (!solid)
        {
            // Queryable for inspection, but does not obstruct the simulation operator.
            // Raycasters explicitly include triggers. Solid geometry retains its collider.
            Collider c = go.GetComponent<Collider>();
            if (c != null) c.isTrigger = true;
        }
        go.isStatic = true;
        return go;
    }
    static GameObject Box(string name, float x,float y,float z,float sx,float sy,float sz, Material material, bool solid = false)
    { return Primitive(PrimitiveType.Cube, name, new Vector3(x,y,z), new Vector3(sx,sy,sz), material, solid); }
    static GameObject Ball(string name, Vector3 pos, float size, Material material, bool solid = false)
    { return Primitive(PrimitiveType.Sphere,name,pos,Vector3.one*size,material,solid); }
    static GameObject Cylinder(string name, Vector3 pos, Vector3 scale, Material material, bool solid = false)
    { return Primitive(PrimitiveType.Cylinder,name,pos,scale,material,solid); }
    static GameObject Pipe(string name, Vector3 a, Vector3 b, float diameter, Material material, bool solid = false)
    {
        Vector3 v = b-a;
        if (v.sqrMagnitude < .0001f) return null;
        GameObject p = Cylinder(name, (a+b)*.5f, new Vector3(diameter,v.magnitude*.5f,diameter),material,solid);
        p.transform.up = v.normalized;
        return p;
    }
    static void Ring(string name, Vector3 origin, float radius, float width, int n, Material mat, Quaternion q)
    {
        for(int i=0;i<n;i++)
        {
            float a = i*Mathf.PI*2f/n, b=(i+1)*Mathf.PI*2f/n;
            Vector3 from=origin+q*new Vector3(Mathf.Cos(a)*radius,Mathf.Sin(a)*radius,0);
            Vector3 to=origin+q*new Vector3(Mathf.Cos(b)*radius,Mathf.Sin(b)*radius,0);
            Pipe(name+" rim",from,to,width,mat);
        }
    }
    static void Rod(string name, Vector3 a, Vector3 b, float width, Material m)
    { Pipe(name,a,b,width,m); }
    static void LightAt(string name,Vector3 pos,Color tint,float intensity,float range,bool pulse=false)
    {
        var go=new GameObject(name);
        go.transform.position=pos;
        go.transform.SetParent(group,true);
        Light l=go.AddComponent<Light>();
        l.type=LightType.Point;l.color=tint;l.intensity=intensity;l.range=range;
        l.shadows=LightShadows.None;
        if(pulse) { var fx=go.AddComponent<XRSceneMotion>(); fx.pulseLight=true;fx.pulseHz=1.5f; }
    }
    static void AreaSign(string label, Vector3 pos, float width, Material face, Material frame)
    {
        Box(label+" sign frame",pos.x,pos.y,pos.z,width+.1f,.86f,.13f,frame);
        Box(label+" sign",pos.x,pos.y,pos.z-.075f,width,.75f,.045f,face);
        var go=new GameObject("Asset sign: "+label);
        go.transform.SetParent(group,true);
        go.transform.position=pos+new Vector3(0,0,-.11f);
        var t=go.AddComponent<TextMesh>();
        t.text=label;t.fontSize=76;t.characterSize=.075f;t.anchor=TextAnchor.MiddleCenter;
        t.alignment=TextAlignment.Center;t.color=Color.white;
        go.AddComponent<BillboardText>();
        var distance=go.AddComponent<ProximityLabel>();distance.maxDistance=19f;
    }
    static void Target(string asset,string scenario,string finding,string severity,string description,Vector3 spot)
    {
        var root=new GameObject("INSPECTION / "+asset);
        root.transform.SetParent(group,true);root.transform.position=spot;
        var data=root.AddComponent<InspectTarget>();
        data.assetId=asset;data.scenarioId=scenario;data.findingTitle=finding;
        data.severity=severity;data.description=description;
        Color c=severity=="high"?new Color(1f,.27f,.13f):new Color(1f,.72f,.18f);
        Material beacon=Mat(severity=="high"?"v2_critical_light":"v2_medium_light",c,null,.2f,0,1,1,true);
        // Accessible, small inspection marker. Unlike v1, no room-size floating labels.
        Cylinder("Subtle target base",spot+new Vector3(0,.028f,0),new Vector3(.56f,.026f,.56f),Mat("marker_base",new Color(.12f,.17f,.20f),null,.34f,.4f));
        Ring("Ground target",spot+new Vector3(0,.065f,0),.42f,.055f,16,beacon,Quaternion.Euler(90,0,0));
        Rod("Marker pole",spot+new Vector3(0,.2f,0),spot+new Vector3(0,1.55f,0),.055f,Mat("marker_pole",new Color(.16f,.22f,.25f),"worn_steel",.55f,.7f));
        var marker=Ball("SELECT with E or Quest trigger",spot+new Vector3(0,1.65f,0),.36f,beacon,true);
        var hit=marker.GetComponent<SphereCollider>();if(hit!=null)hit.radius=1.4f;
        // Target collider is a child of InspectTarget, compatible with the existing raycast.
        marker.transform.SetParent(root.transform,true); marker.isStatic=false;
        var floatingLabel=new GameObject("Near-only label: "+asset);
        floatingLabel.transform.position=spot+new Vector3(0,2.18f,0);
        floatingLabel.transform.SetParent(root.transform,true);
        var tx=floatingLabel.AddComponent<TextMesh>();
        tx.text=asset+"  |  "+finding+"\nSELECT: E   LOG: I   /  SIMULATED";
        tx.anchor=TextAnchor.MiddleCenter;tx.alignment=TextAlignment.Center;
        tx.fontSize=84;tx.characterSize=.075f;tx.color=new Color(.91f,.97f,1f);
        floatingLabel.AddComponent<BillboardText>();
        var near=floatingLabel.AddComponent<ProximityLabel>();near.maxDistance=10f;
    }
    static void ConfigureLighting(Color ambientSky,Color horizon, Color sunColor, float sunIntensity,float fogEnd, Vector3 sunEuler)
    {
        RenderSettings.ambientMode=AmbientMode.Trilight;
        RenderSettings.ambientSkyColor=ambientSky;
        RenderSettings.ambientEquatorColor=Color.Lerp(ambientSky,horizon,.6f);
        RenderSettings.ambientGroundColor=horizon*.66f;
        RenderSettings.reflectionIntensity=.55f;
        RenderSettings.fog=true;
        RenderSettings.fogMode=FogMode.Linear;
        RenderSettings.fogColor=horizon;
        RenderSettings.fogStartDistance=42f;
        RenderSettings.fogEndDistance=fogEnd;
        var skyShader=Shader.Find("Skybox/Procedural");
        if(skyShader!=null)
        {
            string skyPath=ROOT+"/Materials/V2_"+activeScenario+"_skybox.mat";
            Material sky=AssetDatabase.LoadAssetAtPath<Material>(skyPath);
            if(sky==null) { sky=new Material(skyShader); AssetDatabase.CreateAsset(sky,skyPath); }
            if(sky.HasProperty("_SkyTint"))sky.SetColor("_SkyTint",Color.Lerp(ambientSky,Color.white,.48f));
            if(sky.HasProperty("_GroundColor"))sky.SetColor("_GroundColor",horizon);
            if(sky.HasProperty("_AtmosphereThickness"))sky.SetFloat("_AtmosphereThickness",1.25f);
            if(sky.HasProperty("_Exposure"))sky.SetFloat("_Exposure",1.15f);
            RenderSettings.skybox=sky;EditorUtility.SetDirty(sky);
        }
        var lightGo=new GameObject("Directional sun — realistic warm shadows");
        lightGo.transform.SetParent(group,true);lightGo.transform.rotation=Quaternion.Euler(sunEuler);
        var sun=lightGo.AddComponent<Light>();sun.type=LightType.Directional;sun.color=sunColor;
        sun.intensity=sunIntensity;sun.shadows=LightShadows.Soft;
        sun.shadowStrength=.7f;sun.shadowBias=.06f;
        RenderSettings.sun=sun;
        QualitySettings.shadowDistance=65f;
    }
    static void MakePlayer()
    {
        var root=new GameObject("XR Mission Operator — Desktop/Quest");
        root.transform.position=new Vector3(0,0,-8);
        var cc=root.AddComponent<CharacterController>();cc.height=1.8f;cc.radius=.32f;cc.center=new Vector3(0,.92f,0);cc.stepOffset=.18f;
        var cameraGo=new GameObject("Main Camera",typeof(Camera),typeof(AudioListener));
        cameraGo.tag="MainCamera";cameraGo.transform.SetParent(root.transform,false);
        cameraGo.transform.localPosition=new Vector3(0,1.65f,0);
        var cam=cameraGo.GetComponent<Camera>();cam.fieldOfView=78f;
        cam.nearClipPlane=.05f;cam.farClipPlane=155f;
        cam.clearFlags=CameraClearFlags.Skybox;
        root.AddComponent<MissionApiClient>();
        var controller=root.AddComponent<QuestMissionController>();controller.viewCamera=cam;
        controller.simSpeed=2.5f;controller.verticalSpeed=2.8f;controller.targetRange=85f;
    }
    static void Ground(Material mat)
    {
        Box("Ground / natural terrain",0,-.25f,20,124,.5f,128,mat,true);
    }
    static void Bush(float x,float z,Material bark,Material leaf)
    {
        float s=.7f+(float)rng.NextDouble()*.55f;
        Cylinder("Shrub core",new Vector3(x,.21f,z),new Vector3(.10f,.28f,.10f),bark);
        for(int i=0;i<4;i++)
        {
            float a=i*Mathf.PI*.5f;
            var b=Primitive(PrimitiveType.Sphere,"Desert native shrub",new Vector3(x+Mathf.Sin(a)*.16f,.32f,z+Mathf.Cos(a)*.16f),new Vector3(.32f*s,.29f*s,.38f*s),leaf);
        }
    }
    static void PalmTree(float x,float z,float height,Material trunk,Material leaf)
    {
        Vector3 top=new Vector3(x,height,z);
        Cylinder("Date palm trunk",new Vector3(x,height*.5f,z),new Vector3(.36f,height*.5f,.36f),trunk);
        for(int i=0;i<8;i++)
        {
            float a=i*2f*Mathf.PI/8;
            Vector3 end=top+new Vector3(Mathf.Cos(a)*2.5f,-.72f,Mathf.Sin(a)*2.5f);
            var leafGo=Box("Date palm frond",(top.x+end.x)*.5f,(top.y+end.y)*.5f,(top.z+end.z)*.5f,.62f,.08f,2.9f,leaf);
            leafGo.transform.rotation=Quaternion.LookRotation(end-top,Vector3.up)*Quaternion.Euler(-10,0,0);
            leafGo.transform.localScale=new Vector3(.55f,.06f,2.75f);
        }
    }
    static void OutdoorPerimeter(Material dark,Material metallic,Material gravel,Material leaves)
    {
        // Realistic site boundary: no solid arcade walls across visitor's view.
        for(int i=0;i<12;i++)
        {
            float z=-1+i*5f;
            Box("Perimeter fence post L",-28,1.6f,z,.11f,3.2f,.11f,metallic);
            Box("Perimeter fence post R",28,1.6f,z,.11f,3.2f,.11f,metallic);
        }
        Box("Fence top left",-28,3f,27,.06f,.06f,60,dark);
        Box("Fence top right",28,3f,27,.06f,.06f,60,dark);
        for(int i=0;i<13;i++)
        {
            float z=-1+i*4.9f;
            if(i%2==0)
            {
                Bush(-32,z,gravel,leaves);
                Bush(32,z+2,gravel,leaves);
            }
        }
    }
    static void Bollard(float x,float z,Material metal,Material yellow)
    {
        Cylinder("Site bollard",new Vector3(x,.53f,z),new Vector3(.15f,.53f,.15f),metal,true);
        Cylinder("Yellow safety band",new Vector3(x,.93f,z),new Vector3(.155f,.10f,.155f),yellow);
    }
    static void StairsLadder(float x,float z,float h,Material steel)
    {
        Rod("Vertical ladder rail",new Vector3(x-.32f,.05f,z),new Vector3(x-.32f,h,z),.075f,steel);
        Rod("Vertical ladder rail",new Vector3(x+.32f,.05f,z),new Vector3(x+.32f,h,z),.075f,steel);
        for(float y=.35f;y<h;y+=.36f) Rod("Ladder rung",new Vector3(x-.32f,y,z),new Vector3(x+.32f,y,z),.055f,steel);
    }
    static void ValveWheel(float x,float y,float z,Material red,Material dark)
    {
        Vector3 c=new Vector3(x,y,z);
        Ring("Red hand-wheel",c,.47f,.08f,16,red,Quaternion.identity);
        for(int k=0;k<4;k++)
        {
            float a=k*Mathf.PI*.5f;
            Rod("Valve wheel spoke",c,c+new Vector3(Mathf.Cos(a)*.45f,Mathf.Sin(a)*.45f,0),.07f,red);
        }
        Cylinder("Valve stem",c+new Vector3(0,0,.13f),new Vector3(.14f,.12f,.14f),dark);
    }
    static void IndustrialScene()
    {
        ConfigureLighting(new Color(.59f,.68f,.76f),new Color(.79f,.75f,.68f),new Color(1f,.89f,.72f),1.25f,170f,new Vector3(49,-35,0));
        var sand=Mat("desert_ground",Color.white,"desert_gravel",.08f,0,22,22);
        var concrete=Mat("industrial_slab",Color.white,"industrial_concrete",.19f,0,7,13);
        var steel=Mat("galvanized_steel",Color.white,"painted_steel",.48f,.68f,2,3);
        var dark=Mat("dark_steel",new Color(.73f,.78f,.8f),"worn_steel",.38f,.62f,2,2);
        var rust=Mat("corroded_steel",new Color(1f,.76f,.64f),"worn_steel",.20f,.45f,1,3);
        var yellow=Mat("safety_yellow",new Color(.92f,.68f,.10f),null,.21f,.1f);
        var red=Mat("valve_red",new Color(.72f,.17f,.13f),null,.35f,.3f);
        var white=Mat("building_ivory",new Color(.81f,.81f,.76f),"warehouse_plaster",.19f,.02f,2,3);
        var shrub=Mat("scrub_green",new Color(.35f,.42f,.27f),null,.12f);
        group=Group("01 / Terrain & perimeter");Ground(sand);
        Box("Refinery main concrete access road",0,-.025f,22,11,.13f,73,concrete,true);
        for(int z=-5;z<56;z+=5)
        {
            Box("Work lane left stripe",-4.6f,.05f,z,.14f,.016f,3f,yellow);
            Box("Work lane right stripe",4.6f,.05f,z,.14f,.016f,3f,yellow);
        }
        OutdoorPerimeter(dark,steel,sand,shrub);
        for(int i=0;i<9;i++)
        {
            float z=1+i*6f;
            Bollard(-5.7f,z,dark,yellow);Bollard(5.7f,z,dark,yellow);
        }
        group=Group("02 / Process tanks, ladders & catwalks");
        for(int k=0;k<4;k++)
        {
            float x=k%2==0?-16.5f:17.5f;
            float z=11+(k/2)*25f;
            float height=k<2?7f:8.2f;
            Box("Tank concrete foundation",x,.27f,z,8.2f,.54f,8.1f,concrete,true);
            Cylinder("Vertical pressure vessel T0"+(k+1),new Vector3(x,height*.5f+.55f,z),new Vector3(3.05f,height*.5f,3.05f),steel,true);
            Cylinder("Tank domed cap",new Vector3(x,height+.55f,z),new Vector3(3.1f,.24f,3.1f),dark);
            for(int band=0;band<3;band++)
                Cylinder("Welded seam",new Vector3(x,1.2f+band*2.4f,z),new Vector3(3.075f,.055f,3.075f),dark);
            StairsLadder(x+3.1f,z,height,steel);
            Ring("Tank top guard rail",new Vector3(x,height+1f,z),1.85f,.07f,22,yellow,Quaternion.Euler(90,0,0));
            Pipe("Tank outlet",new Vector3(x,2.2f,z+3f),new Vector3(x,2.2f,z+4.8f),.26f,dark);
        }
        group=Group("03 / Pipe racks, supports & valves");
        for(int side=-1;side<=1;side+=2)
        {
            float x=side*8.6f;
            for(int i=0;i<8;i++)
            {
                float z=3+i*6f;
                for(int rail=0;rail<2;rail++)
                {
                    float rx=x+side*rail*2.4f;
                    Box("Steel rack support",rx,2.0f,z,.18f,4f,.24f,steel);
                }
                Box("Cross beam",x+side*1.2f,4.0f,z,2.7f,.20f,.25f,dark);
                Box("Low maintenance beam",x+side*1.2f,2.3f,z,2.7f,.15f,.20f,dark);
            }
            for(int p=0;p<3;p++)
            {
                float px=x+side*(.24f+p*.85f);
                Pipe("Continuous process pipe",new Vector3(px,4.55f,-1),new Vector3(px,4.55f,53),.25f+(p*.055f),p==0?rust:steel);
            }
        }
        // An inspection assembly accessible from the central service road.
        Box("V107 valve platform",1.4f,.36f,8,2.7f,.5f,2.4f,concrete,true);
        Pipe("V107 horizontal process pipe",new Vector3(-2,1.15f,8),new Vector3(4,1.15f,8),.42f,dark,true);
        Box("V107 motor housing",1.3f,1.4f,8,1.0f,.75f,.90f,steel,true);
        ValveWheel(1.3f,2.05f,7.46f,red,dark);
        // Corrosion is specifically modeled, not sensor-measured.
        Pipe("P204 inspection pipe",new Vector3(-3.0f,1.8f,20),new Vector3(2.9f,1.8f,20),.5f,steel,true);
        Pipe("P204 visible simulated corrosion",new Vector3(-1.5f,1.8f,20),new Vector3(-.55f,1.8f,20),.54f,rust);
        for(int k=0;k<3;k++) Box("Pipe P204 concrete saddle",-2f+k*2f,.95f,20,.72f,1.8f,.85f,concrete,true);
        Box("Tank T03 thermometer panel",1.8f,1.4f,35,1.4f,1.9f,.65f,dark,true);
        Ball("Amber simulated heat indicator",new Vector3(1.8f,2.15f,34.6f),.2f,yellow);
        group=Group("04 / Operational buildings & finishing details");
        Box("Instrumentation room",-18f,2.5f,-1,7.4f,5f,6.2f,white,true);
        Box("Operations door",-17f,1.25f,-4.18f,1.7f,2.5f,.12f,dark);
        Box("Switch room glazing",-20f,2.9f,-4.18f,2.3f,1.2f,.13f,Mat("dark_glass",new Color(.12f,.24f,.28f),null,.75f,.1f));
        Box("Personnel shelter roof",0,3.5f,-6,8,.18f,4f,dark);
        for(int x=-3;x<=3;x+=6)for(int z=-7;z<=-5;z+=2)
            Box("Canopy column",x,1.8f,z,.14f,3.5f,.14f,steel);
        AreaSign("PROCESS AREA  /  SIMULATED INSPECTION",new Vector3(0,2.9f,-5.5f),5.0f,dark,steel);
        AreaSign("CAUTION: VALVE V107",new Vector3(4.3f,1.5f,8.5f),2.6f,red,dark);
        AreaSign("EQUIPMENT P204",new Vector3(3.2f,1.5f,20),2.2f,dark,steel);
        for(int k=0;k<7;k++)
        {
            float z=2+k*8f;
            Cylinder("High area work-light pole",new Vector3(5.5f,3.0f,z),new Vector3(.15f,3.0f,.15f),dark);
            Box("Industrial lamp panel",5.12f,6.05f,z,1.2f,.16f,.5f,Mat("light_diffuser",new Color(.94f,.94f,.79f),null,.1f,0,1,1,true));
        }
        group=Group("05 / Actionable simulated inspection points");
        Target("VALVE-V107","adnoc","Gas leak alert","high","Simulated high gas concentration at V107. No physical gas sensor is connected.",new Vector3(2.6f,0,6.7f));
        Target("PIPE-P204","adnoc","Surface corrosion","medium","Simulated corrosion near P204, illustrated by a rust-colored pipe section.",new Vector3(1.0f,0,18.2f));
        Target("TANK-T03","adnoc","High temperature","high","Simulated hot-spot warning from virtual sensor; no thermal image measurement.",new Vector3(3.2f,0,33.2f));
    }
    static void FireExtinguisher(Vector3 p,Material red,Material black)
    {
        Cylinder("Fire extinguisher body",p+new Vector3(0,.67f,0),new Vector3(.24f,.63f,.24f),red);
        Cylinder("Extinguisher neck",p+new Vector3(0,1.34f,0),new Vector3(.12f,.12f,.12f),black);
        Rod("Extinguisher handle",p+new Vector3(-.16f,1.44f,0),p+new Vector3(.18f,1.44f,0),.08f,black);
        Box("Extinguisher wall bracket",p.x,p.y+.73f,p.z+.18f,.38f,.08f,.08f,black);
    }
    static void AlarmLamp(Vector3 pos,Material red)
    {
        Cylinder("Emergency lamp base",pos,new Vector3(.22f,.07f,.22f),Mat("lamp_black",new Color(.07f,.09f,.11f)));
        Ball("Emergency beacon diffuser",pos+new Vector3(0,.22f,0),.31f,red);
        LightAt("Emergency beacon light",pos+new Vector3(0,.22f,0),new Color(1,.22f,.09f),2f,4f,true);
    }
    static void Smoke(Vector3 location)
    {
        var smoke=new GameObject("SIMULATED / volumetric-looking smoke plume (particles)");
        smoke.transform.SetParent(group,true);
        smoke.transform.position=location;
        var sys=smoke.AddComponent<ParticleSystem>();
        var main=sys.main;
        main.loop=true;
        main.duration=6f;
        main.startLifetime=new ParticleSystem.MinMaxCurve(2.8f,4.2f);
        main.startSpeed=new ParticleSystem.MinMaxCurve(.22f,.48f);
        main.startSize=new ParticleSystem.MinMaxCurve(1.1f,2.6f);
        main.startColor=new ParticleSystem.MinMaxGradient(new Color(.35f,.39f,.38f,.2f));
        main.maxParticles=56;
        main.simulationSpace=ParticleSystemSimulationSpace.World;
        var emission=sys.emission;emission.rateOverTime=9f;
        var shape=sys.shape;shape.shapeType=ParticleSystemShapeType.Cone;
        shape.angle=12f;shape.radius=.75f;
        var col=sys.colorOverLifetime;col.enabled=true;
        Gradient g=new Gradient();
        g.SetKeys(new GradientColorKey[]{
            new GradientColorKey(new Color(.52f,.53f,.51f),0),
            new GradientColorKey(new Color(.30f,.32f,.33f),1)
        },new GradientAlphaKey[]{
            new GradientAlphaKey(0f,0),new GradientAlphaKey(.28f,.18f),
            new GradientAlphaKey(.15f,.65f),new GradientAlphaKey(0f,1f)
        });
        col.color=new ParticleSystem.MinMaxGradient(g);
        var velocity=sys.velocityOverLifetime;velocity.enabled=true;
        velocity.y=new ParticleSystem.MinMaxCurve(.4f);
        var renderer=sys.GetComponent<ParticleSystemRenderer>();
        Shader pShader=Shader.Find("Universal Render Pipeline/Particles/Unlit");
        if (pShader==null)pShader=Shader.Find("Particles/Standard Unlit");
        if (pShader!=null)
        {
            var material=Mat("smoke_particle",new Color(.7f,.73f,.71f,.27f));
            if(material.shader!=pShader)material.shader=pShader;
            if (material.HasProperty("_Surface")) material.SetFloat("_Surface",1f);
            if (material.HasProperty("_Blend")) material.SetFloat("_Blend",0f);
            material.renderQueue=3000;
            material.SetOverrideTag("RenderType","Transparent");
            material.SetInt("_SrcBlend",(int)BlendMode.SrcAlpha);
            material.SetInt("_DstBlend",(int)BlendMode.OneMinusSrcAlpha);
            material.SetInt("_ZWrite",0);
            material.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            renderer.sharedMaterial=material;
        }
    }
    static void EmergencyExit(Vector3 pos,Material dark,Material glowing,Material wall)
    {
        Box("Exit frame left",pos.x-1.0f,1.5f,pos.z,.2f,3f,.24f,dark);
        Box("Exit frame right",pos.x+1.0f,1.5f,pos.z,.2f,3f,.24f,dark);
        Box("Exit frame header",pos.x,3f,pos.z,2.2f,.18f,.24f,dark);
        Box("Exit emergency door",pos.x,1.4f,pos.z+.12f,1.75f,2.75f,.13f,wall);
        Box("Exit push bar",pos.x,1.08f,pos.z-.01f,1.1f,.1f,.13f,dark);
        Box("Illuminated exit lamp",pos.x,3.5f,pos.z-.08f,2f,.45f,.09f,glowing);
    }
    static void StorageCrate(Vector3 pos,Material wall,Material trim)
    {
        Box("Industrial cargo pallet",pos.x,.15f,pos.z,1.4f,.30f,1.1f,trim,true);
        Box("Stacked maintenance crate",pos.x,.73f,pos.z,1.32f,.85f,1.05f,wall,true);
        for(int i=-1;i<=1;i+=2)
        {
            Box("Transport crate corner",pos.x+i*.55f,.78f,pos.z-.54f,.10f,.80f,.05f,trim);
        }
    }
    static void CableTray(float x,float y,float z,float length,Material metal)
    {
        Box("Ceiling cable tray",x,y,z,1.2f,.10f,length,metal);
        Box("Cable tray left rail",x-.60f,y+.15f,z,.06f,.3f,length,metal);
        Box("Cable tray right rail",x+.60f,y+.15f,z,.06f,.3f,length,metal);
    }
    static void CivilDefenceScene()
    {
        ConfigureLighting(new Color(.54f,.62f,.69f),new Color(.72f,.68f,.63f),new Color(1f,.90f,.73f),1.05f,145f,new Vector3(57,-24,0));
        var concrete=Mat("warehouse_floor",Color.white,"warehouse_concrete",.20f,0,6,12);
        var plaster=Mat("firehall_wall",Color.white,"warehouse_plaster",.21f,0,4,4);
        var pale=Mat("beige_cladding",new Color(.86f,.87f,.85f),"warehouse_plaster",.22f,0,2,3);
        var steel=Mat("firehall_steel",Color.white,"painted_steel",.5f,.56f);
        var dark=Mat("firehall_dark",new Color(.23f,.28f,.31f),"worn_steel",.34f,.45f);
        var red=Mat("fire_safety_red",new Color(.89f,.12f,.11f),null,.33f,.24f);
        var amber=Mat("emergency_amber",new Color(.97f,.60f,.14f),null,.18f,0,1,1,true);
        var green=Mat("emergency_exit_green",new Color(.14f,.86f,.43f),null,.15f,0,1,1,true);
        var paint=Mat("white_paint",new Color(.86f,.89f,.85f),null,.21f);
        var stripe=Mat("floor_yellow",new Color(.85f,.68f,.11f),null,.18f);
        group=Group("01 / Fire & emergency facility architecture");
        Ground(Mat("external_gravel",Color.white,"desert_gravel",.1f,0,24,24));
        Box("Main warehouse slab",0,-.018f,23,18,.10f,66,concrete,true);
        Box("Outside emergency driveway",0,-.025f,-13,18,.1f,21,Mat("firehall_road",Color.white,"asphalt_road",.16f,0,6,10),true);
        // Open front allows entry; roof is full-height instead of the old dark tunnel.
        Box("Industrial hall wall left",-8.85f,3.05f,22,.35f,6.1f,56,plaster,true);
        Box("Industrial hall wall right",8.85f,3.05f,22,.35f,6.1f,56,plaster,true);
        Box("Rear hall wall",0,3.05f,50,18,.35f,6.1f,plaster,true);
        for(int i=0;i<9;i++)
        {
            float z=1+i*6;
            for(int side=-1;side<=1;side+=2)
            {
                Box("Blue structural steel column",side*8.3f,3.2f,z,.38f,6.4f,.40f,steel,true);
                Box("Safety column foot",side*8.3f,.42f,z,.65f,.85f,.66f,stripe);
            }
            Box("Roof transverse beam",0,6.1f,z,17,.35f,.48f,steel);
            if(i<8)
            {
                Box("Insulated roof panel",0,6.35f,z+3,17,.12f,5.55f,pale);
                Box("Daylight roof light strip",0,6.30f,z+3,1.1f,.04f,4.6f,Mat("roof_light",new Color(.78f,.88f,.90f),null,.09f,0,1,1,true));
            }
        }
        for(int side=-1;side<=1;side+=2)
        {
            Box("Mid-wall contrasting protective panel",side*8.64f,1.18f,23,.10f,2.28f,54,dark);
            Box("Lower yellow wall safety stripe",side*8.54f,.23f,23,.04f,.18f,54,stripe);
        }
        // The central 5 m access lane is clear for robot movement and headset visitors.
        for(int i=0;i<11;i++)
        {
            float z=-1+i*5;
            Box("Access lane dashed stripe left",-3.0f,.06f,z,.10f,.015f,2.9f,stripe);
            Box("Access lane dashed stripe right",3.0f,.06f,z,.10f,.015f,2.9f,stripe);
        }
        group=Group("02 / Emergency-response equipment");
        for(int i=0;i<6;i++)
        {
            float z=4+i*8f;
            Box("LED industrial luminaire",-3f,5.95f,z,2.2f,.14f,.42f,paint);
            Box("LED industrial luminaire",3f,5.95f,z,2.2f,.14f,.42f,paint);
            LightAt("Work-light warm bounce",new Vector3(0,5.5f,z),new Color(.93f,.95f,1f),1.2f,7f);
        }
        CableTray(-6.4f,5.45f,23,52f,dark);
        Pipe("Overhead sprinkler main",new Vector3(5.7f,5.7f,0),new Vector3(5.7f,5.7f,47),.12f,red);
        for(int i=0;i<9;i++)
        {
            float z=3+i*5f;
            Pipe("Sprinkler branch",new Vector3(5.7f,5.7f,z),new Vector3(-4f,5.7f,z),.065f,red);
            Cylinder("Sprinkler head",new Vector3(0,5.4f,z),new Vector3(.13f,.18f,.13f),red);
        }
        // Electrical alarm panel on left wall and fire extinguishers.
        Box("Fire alarm panel housing",-7.9f,1.65f,8,.55f,1.25f,1.75f,red,true);
        Box("Fire panel display",-7.58f,1.88f,8,.08f,.56f,1.19f,dark);
        for(int i=0;i<4;i++) Ball("Fire panel status LED",new Vector3(-7.53f,1.35f,7.55f+i*.30f),.095f,i==0?red:green);
        AlarmLamp(new Vector3(-7.25f,2.58f,8),red);
        for(int i=0;i<6;i++) FireExtinguisher(new Vector3(-8.1f,0,3+i*8),red,dark);
        // E02 exit is intentionally obstructed by crates to tell an actionable story.
        EmergencyExit(new Vector3(7.82f,0,20),dark,green,pale);
        StorageCrate(new Vector3(5.8f,0,19.4f),pale,dark);
        StorageCrate(new Vector3(6.8f,0,20.1f),pale,dark);
        Box("Marked designated emergency walkway",3.95f,.07f,31,.24f,.017f,38,stripe);
        for(int k=0;k<4;k++)
        {
            Box("Utility maintenance cabinet",-6.55f,1.28f,29+k*4,1.9f,2.5f,1.4f,steel,true);
            Box("Cabinet door split",-6.55f,1.2f,28.26f+k*4,.05f,1.7f,.035f,dark);
        }
        AreaSign("EMERGENCY RESPONSE TRAINING / SIMULATED",new Vector3(0,4.4f,3),5.9f,dark,steel);
        AreaSign("ZONE F01 / FIRE PANEL",new Vector3(-6.2f,3.45f,8),2.4f,red,dark);
        AreaSign("EXIT E02",new Vector3(5f,3.55f,19.8f),1.8f,green,dark);
        group=Group("03 / Simulated smoke and warning effects");
        Box("Restricted area marker",0,.075f,34,5.6f,.02f,.15f,amber);
        Smoke(new Vector3(2.1f,.20f,35));
        AlarmLamp(new Vector3(2.5f,1.8f,33.1f),red);
        group=Group("04 / Simulated inspection points");
        Target("PANEL-F01","civil_defense","Fire panel alarm","high","Simulated fire-alarm panel fault in the emergency training facility.",new Vector3(-4.5f,0,8));
        Target("EXIT-E02","civil_defense","Blocked emergency exit","high","Simulated emergency exit obstructed by maintenance crates.",new Vector3(3.4f,0,19.2f));
        Target("ZONE-SMOKE","civil_defense","Smoke-filled corridor","medium","Particle-based simulated smoke. No actual fire or gas concentration measured.",new Vector3(-1.4f,0,33.3f));
    }

    static void TrafficCone(float x,float z,Material orange,Material white,Material dark)
    {
        Box("Weighted traffic cone base",x,.085f,z,.55f,.17f,.55f,dark);
        // Five rings taper for an original, unmistakable traffic-cone shape.
        for(int i=0;i<5;i++)
        {
            float s=.33f-i*.045f;
            Cylinder("Traffic safety cone section",new Vector3(x,.25f+i*.16f,z),new Vector3(s,.082f,s),i==2?white:orange);
        }
    }
    static void GenericVehicle(string name, Vector3 pos, float yaw, Material body,Material glass,Material rubber,Material lights,bool emergency=false)
    {
        var root=Group(name+" — generic synthetic 3D vehicle");
        root.position=pos; root.rotation=Quaternion.Euler(0,yaw,0);
        // Build using local-to-world placement but preserve vehicle orientation.
        Action<string,Vector3,Vector3,Material,bool> cube=(label,lp,ls,mat,solid)=>
        {
            var p=Primitive(PrimitiveType.Cube,label,root.TransformPoint(lp),ls,mat,solid,root);
            p.transform.rotation=root.rotation;
        };
        cube("Automotive lower chassis",new Vector3(0,.75f,0),new Vector3(1.85f,.63f,4.05f),body,true);
        cube("Sculpted front bonnet",new Vector3(0,1.16f,1.26f),new Vector3(1.72f,.23f,1.24f),body,false);
        cube("Vehicle roof",new Vector3(0,1.65f,-.30f),new Vector3(1.46f,.16f,2.0f),body,false);
        cube("Vehicle windshield",new Vector3(0,1.51f,.66f),new Vector3(1.39f,.72f,.12f),glass,false);
        cube("Rear window",new Vector3(0,1.51f,-1.30f),new Vector3(1.39f,.70f,.12f),glass,false);
        for(int side=-1;side<=1;side+=2)
        {
            cube("Side passenger windows",new Vector3(side*.74f,1.48f,-.29f),new Vector3(.075f,.54f,1.65f),glass,false);
            cube("Side door line",new Vector3(side*.92f,.85f,-.36f),new Vector3(.02f,.035f,1.5f),rubber,false);
            for(int ax=-1;ax<=1;ax+=2)
            {
                var wheel=Cylinder("Realistic black wheel",root.TransformPoint(new Vector3(side*.96f,.45f,ax*1.29f)),new Vector3(.72f,.17f,.72f),rubber,true);
                wheel.transform.SetParent(root,true);
                wheel.transform.rotation=root.rotation*Quaternion.Euler(0,0,90);
                var hub=Cylinder("Alloy wheel hub",root.TransformPoint(new Vector3(side*1.04f,.45f,ax*1.29f)),new Vector3(.33f,.18f,.33f),Mat("wheel_hub",new Color(.64f,.68f,.7f),null,.47f,.68f));
                hub.transform.SetParent(root,true);hub.transform.rotation=root.rotation*Quaternion.Euler(0,0,90);
            }
        }
        for(int side=-1;side<=1;side+=2)
        {
            cube("Headlight",new Vector3(side*.66f,.95f,2.05f),new Vector3(.39f,.21f,.07f),lights,false);
            cube("Tail lamp",new Vector3(side*.69f,.94f,-2.04f),new Vector3(.36f,.23f,.06f),Mat("tail_lamp",new Color(.76f,.09f,.08f),null,.3f,0,1,1,true),false);
        }
        cube("Blank simulated registration plate",new Vector3(0,.7f,-2.075f),new Vector3(.58f,.17f,.03f),Mat("mock_plate",new Color(.89f,.88f,.85f),null,.4f),false);
        if(emergency)
        {
            cube("Safety vehicle blue flashing bar",new Vector3(-.36f,1.81f,-.15f),new Vector3(.52f,.16f,.30f),Mat("emergency_blue",new Color(.1f,.35f,.95f),null,.22f,0,1,1,true),false);
            cube("Safety vehicle red flashing bar",new Vector3(.36f,1.81f,-.15f),new Vector3(.52f,.16f,.30f),Mat("emergency_red",new Color(1f,.16f,.12f),null,.22f,0,1,1,true),false);
        }
    }
    static void Streetlight(float x,float z,Material pole,Material luminaire)
    {
        Cylinder("Modern street light pole",new Vector3(x,3.8f,z),new Vector3(.19f,3.8f,.19f),pole);
        Pipe("Street light overhang",new Vector3(x,7.4f,z),new Vector3(x+1.9f,7.4f,z),.16f,pole);
        Box("Street light head",x+2.0f,7.31f,z,1.1f,.16f,.39f,luminaire);
    }
    static void JerseyBarrier(float x,float z,Material concrete,Material red)
    {
        Box("Portable highway crash barrier",x,.57f,z,2.6f,1.1f,.55f,concrete,true);
        for(int side=-1;side<=1;side+=2)
        {
            Box("Reflective safety chevron",x+side*.72f,.68f,z-.30f,.55f,.27f,.035f,red);
        }
    }
    static void PoliceScene()
    {
        ConfigureLighting(new Color(.57f,.67f,.75f),new Color(.79f,.69f,.59f),new Color(1f,.77f,.56f),1.1f,190f,new Vector3(66,-40,0));
        var desert=Mat("police_site_desert",Color.white,"desert_gravel",.09f,0,18,22);
        var asphalt=Mat("police_asphalt",Color.white,"asphalt_road",.13f,0,6,14);
        var pavement=Mat("police_road_edge",Color.white,"roadside_pavement",.20f,0,5,12);
        var white=Mat("lane_mark_white",new Color(.91f,.89f,.83f),null,.17f);
        var yellow=Mat("lane_mark_yellow",new Color(.98f,.80f,.29f),null,.16f);
        var orange=Mat("workzone_orange",new Color(1f,.39f,.06f),null,.3f);
        var black=Mat("police_traffic_black",new Color(.13f,.15f,.16f),null,.13f);
        var metal=Mat("police_safety_metal",Color.white,"painted_steel",.44f,.48f);
        var glass=Mat("police_glass",new Color(.16f,.28f,.34f),null,.72f,.1f);
        var silver=Mat("police_vehicle_silver",new Color(.86f,.84f,.78f),"vehicle_paint",.69f,.50f);
        var gray=Mat("police_vehicle_gray",new Color(.52f,.57f,.60f),"vehicle_paint",.61f,.44f);
        var darkBlue=Mat("police_synthetic_response_car",new Color(.11f,.26f,.40f),"vehicle_paint",.59f,.4f);
        var lamp=Mat("police_headlight",new Color(.93f,.89f,.72f),null,.22f,0,1,1,true);
        var olive=Mat("palm_leaf",new Color(.20f,.38f,.20f),null,.20f);
        var bark=Mat("palm_trunk",Color.white,"palm_bark",.23f,0,2,3);
        group=Group("01 / Natural UAE highway setting");
        Ground(desert);
        Box("Highway surface",0,-.015f,22,20,.10f,90,asphalt,true);
        Box("Shoulder / roadside left",-11.2f,-.01f,22,2.4f,.14f,90,pavement,true);
        Box("Shoulder / roadside right",11.2f,-.01f,22,2.4f,.14f,90,pavement,true);
        for(int z=-12;z<=59;z+=6)
        {
            Box("Broken lane divider L",-3.3f,.061f,z,.15f,.015f,3.2f,white);
            Box("Broken lane divider R",3.3f,.061f,z,.15f,.015f,3.2f,white);
            Box("Highway central divide",0,.059f,z,.11f,.018f,2.4f,yellow);
        }
        Box("Outer solid white line L",-9.25f,.06f,20,.14f,.014f,86,white);
        Box("Outer solid white line R",9.25f,.06f,20,.14f,.014f,86,white);
        Box("Street kerb L",-10.2f,.16f,22,.22f,.32f,90,pavement);
        Box("Street kerb R",10.2f,.16f,22,.22f,.32f,90,pavement);
        for(int i=0;i<7;i++)
        {
            int z=-11+i*11;
            if(i%2==0)
            {
                PalmTree(-16.0f,z+3,5.2f,bark,olive);
                PalmTree(16.0f,z+5,5.8f,bark,olive);
            }
        }
        for(int i=0;i<5;i++)
        {
            float z=-10+i*17;
            Streetlight(-11.4f,z,metal,lamp);
        }
        // A few non-interactive distant city shapes provide depth, no fake authority logos.
        for(int k=0;k<9;k++)
        {
            float x=-39+k*9.4f;
            float z=75+(float)rng.NextDouble()*10f;
            float h=6f+(float)rng.NextDouble()*13f;
            Box("Distant urban warehouse / horizon",x,h*.5f,z,5.5f,h,4.8f,Mat("police_distant_buildings",new Color(.57f,.55f,.5f),"warehouse_plaster",.19f,0,2,3));
        }
        group=Group("02 / Road incident / realistic vehicle props");
        GenericVehicle("Simulated road vehicle A",new Vector3(1.9f,0,10f),-17f,silver,glass,black,lamp);
        GenericVehicle("Simulated road vehicle B",new Vector3(-1.45f,0,15.2f),21f,gray,glass,black,lamp);
        GenericVehicle("Generic emergency response support car",new Vector3(7.0f,0,28f),3f,darkBlue,glass,black,lamp,true);
        for(int i=0;i<9;i++)
        {
            float z=5+i*3.0f;
            TrafficCone(i%2==0?-5.7f:5.7f,z,orange,white,black);
        }
        for(int i=0;i<4;i++) JerseyBarrier(-7.0f+i*2.7f,34,pavement,orange);
        Box("Brake skid mark A",1.7f,.067f,5.7f,.20f,.015f,3.6f,black);
        Box("Brake skid mark B",2.6f,.067f,5.3f,.19f,.015f,4.4f,black);
        // Generic scene marker with no personally identifying or forensic details.
        Box("Simulated documentation marker",1.0f,.37f,36,.65f,.7f,.18f,yellow);
        Box("Generic incident evidence tag",1.0f,.80f,35.88f,.65f,.17f,.08f,black);
        for(int i=0;i<6;i++)
        {
            float x=-1.2f+(float)rng.NextDouble()*4.2f;
            float z=18+(float)rng.NextDouble()*3.0f;
            Box("Generic non-identifiable scene debris",x,.1f,z,.18f,.18f,.42f,black);
        }
        AreaSign("SIMULATED ROAD-INCIDENT ASSESSMENT",new Vector3(0,3.7f,-4.5f),5.1f,black,metal);
        AreaSign("ROAD WORK / CONTROLLED ZONE",new Vector3(-6.9f,2.2f,30),3.4f,orange,black);
        group=Group("03 / Three training inspection points");
        Target("VEHICLE-A1","police","Vehicle hazard","high","Simulated road collision and vehicle hazard. Not a real incident or forensic finding.",new Vector3(4.1f,0,8.1f));
        Target("BARRIER-B2","police","Restricted perimeter","medium","Simulated perimeter assessment for safer scene access.",new Vector3(-3.7f,0,27.5f));
        Target("EVIDENCE-E3","police","Scene documentation","medium","Synthetic evidence training marker; not for legal chain of custody.",new Vector3(2.9f,0,35.1f));
    }


    // More context at visitor eye-height; no proprietary models or real restricted layouts.
    static void IndustrialExtraDetail()
    {
        group=Group("06 / Enhanced refinery equipment — training assets");
        var galvanized=Mat("v3_galvanized",new Color(.77f,.81f,.83f),"worn_steel",.51f,.72f);
        var black=Mat("v3_rubber",new Color(.12f,.15f,.17f),null,.13f,.07f);
        var teal=Mat("v3_pipe_teal",new Color(.14f,.43f,.49f),"painted_steel",.5f,.7f);
        var red=Mat("v3_detail_valve",new Color(.81f,.14f,.10f),null,.4f,.32f);
        var amber=Mat("v3_amber_pilot",new Color(1f,.66f,.19f),null,.12f,0,1,1,true);
        var pale=Mat("v3_scratched_panel",new Color(.76f,.79f,.73f),"warehouse_plaster",.31f,.10f);
        var concrete=Mat("v3_small_slab",Color.white,"industrial_concrete",.16f);
        // Two raised pump skids beside the main access lane, each with motor, housing, and flanges.
        for(int i=0;i<2;i++)
        {
            float z=12f+i*23f, x=-6.7f;
            Box("P-"+(i+1)+" pump skid concrete base",x,.29f,z,3.1f,.57f,3.4f,concrete,true);
            Cylinder("Pump stainless casing",new Vector3(x,1.35f,z),new Vector3(.78f,.67f,.78f),teal,true);
            Cylinder("Electric motor enclosure",new Vector3(x,1.16f,z-1.0f),new Vector3(.55f,.48f,.55f),galvanized);
            for(int rib=0;rib<6;rib++)
                Cylinder("Electric motor cooling fin",new Vector3(x,1.15f,z-1.5f+rib*.19f),new Vector3(.58f,.035f,.58f),black);
            Pipe("Pump suction line",new Vector3(x-1.75f,1.4f,z),new Vector3(x-.7f,1.4f,z),.28f,galvanized,true);
            Pipe("Pump discharge elbow",new Vector3(x+.8f,1.4f,z),new Vector3(x+1.3f,1.95f,z),.23f,teal);
            ValveWheel(x+1.45f,2.1f,z,red,black);
            for(int side=-1;side<=1;side+=2)
                Box("Site skid yellow guard",x+side*1.55f,.74f,z,.10f,1.35f,3.35f,Mat("v3_rail_yellow",new Color(.91f,.70f,.10f)));
        }
        // Process gauges give a sense of true instrumented equipment.
        for(int i=0;i<7;i++)
        {
            float z=5f+i*7.4f, x=5.8f;
            Pipe("Pressure gauge impulse tap",new Vector3(x,.9f,z),new Vector3(x,1.8f,z),.07f,galvanized);
            Cylinder("Round pressure gauge stainless bezel",new Vector3(x,2f,z),new Vector3(.41f,.09f,.41f),galvanized);
            Ball("Pressure gauge dial",new Vector3(x,2.05f,z),.49f,pale);
            Box("Gauge red pointer",x,2.07f,z,.04f,.04f,.32f,red);
            Ball("Instrument healthy pilot",new Vector3(x+.48f,1.9f,z),.12f,amber);
        }
        // Walkway grilles and process heat tracing.
        for(int i=0;i<13;i++)
        {
            float z=6f+i*3.65f;
            Box("Perforated inspection walkway grille",-4.3f,.065f,z,1.2f,.045f,2.6f,galvanized);
            for(int j=0;j<5;j++)
                Box("Walkway drainage slot",-4.7f+j*.2f,.10f,z,.055f,.015f,2.55f,black);
        }
    }

    static void CivilDefenceExtraDetail()
    {
        group=Group("05 / Fire response and maintenance details — training assets");
        var red=Mat("v3_fire_red",new Color(.82f,.12f,.10f),null,.36f,.19f);
        var pipe=Mat("v3_fire_pipe",new Color(.70f,.75f,.78f),"painted_steel",.38f,.55f);
        var yellow=Mat("v3_fire_yellow",new Color(.93f,.76f,.20f),null,.26f);
        var black=Mat("v3_fire_black",new Color(.10f,.13f,.16f),null,.21f);
        var steel=Mat("v3_fire_wallsteel",new Color(.61f,.68f,.71f),"painted_steel",.42f,.66f);
        // Floor hydrant manifold in a side bay, distinct from central egress path.
        Box("Emergency pump plinth",-6.1f,.22f,15,2.3f,.44f,2.8f,steel,true);
        Cylinder("Fire pressure pump motor",new Vector3(-6.1f,.92f,15),new Vector3(.59f,.50f,.59f),red,true);
        for(int i=0;i<3;i++)
        {
            float z=14.3f+i*.72f;
            Pipe("Fire-hose manifold steel pipe",new Vector3(-7.8f,1.3f,z),new Vector3(-4.8f,1.3f,z),.12f,red);
            Cylinder("Fire pump pressure gauge",new Vector3(-4.8f,1.72f,z),new Vector3(.23f,.09f,.23f),steel);
        }
        for(int i=0;i<4;i++)
        {
            float z=12f+i*9.7f;
            Cylinder("Hose reel drum",new Vector3(7.5f,2.05f,z),new Vector3(.69f,.17f,.69f),red);
            Ring("Fire hose reel coil",new Vector3(7.5f,2.05f,z),.54f,.07f,14,black,Quaternion.identity);
            Box("Fire response hose storage",7.15f,1.18f,z,.6f,.75f,1.1f,steel);
            Box("Emergency floor access marker",3.2f,.084f,z,1.15f,.015f,.12f,yellow);
        }
        for(int i=0;i<7;i++)
        {
            float z=6+i*6.4f;
            Box("Painted yellow safety walkway arrow",0,.076f,z,.24f,.018f,1.10f,yellow);
            Box("Arrow head left",-.18f,.079f,z+.35f,.39f,.02f,.14f,yellow);
            Box("Arrow head right",.18f,.079f,z+.35f,.39f,.02f,.14f,yellow);
        }
    }

    static void PoliceExtraDetail()
    {
        group=Group("04 / Roadside operational realism — training assets");
        var orange=Mat("v3_traffic_orange",new Color(.98f,.41f,.09f),null,.26f);
        var silver=Mat("v3_traffic_silver",new Color(.60f,.65f,.67f),"painted_steel",.53f,.66f);
        var white=Mat("v3_traffic_white",new Color(.89f,.89f,.83f),null,.2f);
        var asphalt=Mat("v3_traffic_dark",new Color(.20f,.21f,.21f),"asphalt_road",.08f);
        var green=Mat("v3_roadside_green",new Color(.24f,.48f,.31f),null,.18f);
        // Roadside cabinets, communication poles and route bollards.
        for(int i=0;i<6;i++)
        {
            float z=-7+i*12f;
            Box("Road-side sensor access cabinet",-12.5f,.68f,z,.78f,1.35f,.65f,silver,true);
            Box("Maintenance cabinet lock",-12.03f,.83f,z,.06f,.14f,.08f,asphalt);
            Cylinder("Roadside utility marker",new Vector3(12.4f,.42f,z),new Vector3(.19f,.4f,.19f),orange);
            Ball("Marker reflective top",new Vector3(12.4f,.82f,z),.24f,white);
        }
        for(int i=0;i<6;i++)
        {
            float z=1.5f+i*10.6f;
            Box("Pavement chevron left",-9.45f,.077f,z,.7f,.012f,.17f,white);
            Box("Pavement chevron right",9.45f,.077f,z,.7f,.012f,.17f,white);
        }
        Box("Incident safe-zone cordon floor rail",7.1f,.20f,18.6f,.10f,.35f,13.1f,orange);
        for(int i=0;i<4;i++)
            Box("Road shoulder temporary sign base",8.5f,.36f,18f+i*3.3f,.65f,.74f,.19f,green);
    }

    [MenuItem("Tatweer XR/Generate Realistic Environments v3 (Interactive Inspection)")]
    [MenuItem("Tatweer XR/Generate Realistic Environments v2 (All 3)")]
    [MenuItem("Tatweer XR/Generate or Reset All Three Scenarios")]
    public static void BuildAll()
    {
        if(!EditorUtility.DisplayDialog("Tatweer XR / Interactive Realism v3",
            "Regenerate ADNOC, CivilDefence and Police scenes with detailed natural environments? Existing generated scene edits will be replaced. The backend, API settings and robot safety are unchanged.",
            "Regenerate all 3", "Cancel"))return;
        if(!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
        mats.Clear();rng=new System.Random(20261118);
        string folder=ROOT+"/Scenes";
        if(!AssetDatabase.IsValidFolder(folder))AssetDatabase.CreateFolder(ROOT,"Scenes");
        string[] names={"ADNOC","CivilDefence","Police"};
        for(int i=0;i<names.Length;i++)
        {
            Scene scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            activeScenario=names[i];
            group=Group("Environment / "+names[i]);
            if(i==0) {IndustrialScene();IndustrialExtraDetail();}
            else if(i==1) {CivilDefenceScene();CivilDefenceExtraDetail();}
            else {PoliceScene();PoliceExtraDetail();}
            MakePlayer();
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene,folder+"/"+names[i]+".unity");
        }
        EditorBuildSettings.scenes=new[]{
            new EditorBuildSettingsScene(folder+"/ADNOC.unity",true),
            new EditorBuildSettingsScene(folder+"/CivilDefence.unity",true),
            new EditorBuildSettingsScene(folder+"/Police.unity",true)};
        AssetDatabase.SaveAssets();
        EditorSceneManager.OpenScene(folder+"/ADNOC.unity");
        Debug.Log("TATWEER XR INTERACTIVE v3: Three detailed simulated environments rebuilt. Port and real-robot safety unchanged.");
        EditorUtility.DisplayDialog("Tatweer XR / Interactive Realism v3",
            "All three simulated environments rebuilt. W/S move, A/D turn, RMB look, Space up, Ctrl down, mouse wheel zoom, E select, I log observation, C capture, Z magnifier, N switch.","OK");
    }
}
#endif
