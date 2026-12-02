using System;
using System.Linq;
using TatweerXR.ReferenceStudy.Editor;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex.Editor
{
    public static class SolarEnvironment
    {
        const string Root = "Assets/TatweerSolarStudy";
        const string Generated = Root + "/Generated/";
        const float RowDepth = 16.80f;
        public const float VerticalFov = 68.59559f;

        static Transform Find(Transform root, string name) => root.GetComponentsInChildren<Transform>(true).First(t => t.name == name);

        public static Vector3 Populate(Transform env)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(Root + "/Models/Solar_PV_reference_study.fbx");
            var model = (GameObject)PrefabUtility.InstantiatePrefab(prefab, env);
            var camera = model.GetComponentInChildren<Camera>(true);
            var heading = Quaternion.LookRotation(Vector3.ProjectOnPlane(camera.transform.forward, Vector3.up), Vector3.up);
            model.transform.rotation = Quaternion.Inverse(heading) * model.transform.rotation;
            camera.name = "Solar reference pose";
            camera.tag = "Untagged";
            camera.enabled = false;
            camera.usePhysicalProperties = false;
            camera.fieldOfView = VerticalFov;
            var row = Setup(model.transform);
            Landmark(model.transform, "Top right of nearest left module", new Vector3(1.11f,2.55f,-2.22f));
            Landmark(model.transform, "Lower right of the same module", new Vector3(.90f,.51f,-1.20f));
            Landmark(model.transform, "Center of the cabin double doors", new Vector3(-3.114f,1.077f,-10.903f));
            Landmark(model.transform, "Right-front row top left corner", new Vector3(-2.68f,1.56f,-3.513f));
            ApplyLook(model.transform);
            foreach (var filter in model.GetComponentsInChildren<MeshFilter>())
            {
                // The bounded travel surface supplies the walkable floor. Keep loose stones and the 340 m
                // field backdrop out of the nav mesh; use the real cabin, piles and table shapes as obstacles.
                if (filter.name == "Gravel lane" || filter.name == "Near aggregate surface" || filter.name == "Foreground angular gravel")
                    filter.gameObject.layer = TatweerXR.Remaster.RemasterLayers.Scenery;
                if (filter.name == "Inverter cabin and site works" || filter.name == "Galvanised fixed piles and cast footings" ||
                    filter.name == "Field modules and rotating steel" || filter.name == "Foreground tracker table")
                    filter.gameObject.AddComponent<MeshCollider>().sharedMesh = filter.sharedMesh;
            }
            return row.deposit.position;
        }

        static void Landmark(Transform model, string title, Vector3 localPosition)
        {
            var point = new GameObject("QA:" + title).transform;
            point.SetParent(model,false);
            point.localPosition = localPosition;
        }

        internal static SolarRowCondition Setup(Transform model)
        {
            TatweerSolarStudySetup.EnsureGeneratedFolder();
            var mats = TatweerSolarStudySetup.MakeMaterials();
            var glass = mats["PV laminated cells"];
            glass.SetColor("_BaseColor", new Color(.72f,.91f,1,1));
            glass.SetFloat("_Smoothness",.57f);
            var aggregate=mats["Crushed aggregate"];
            aggregate.SetColor("_BaseColor",new Color(.90f,.88f,.88f));
            EditorUtility.SetDirty(aggregate);
            EditorUtility.SetDirty(glass);
            const string coatingPath=Generated+"Landscape PV anti-reflective glass.mat";
            var landscapeGlass=AssetDatabase.LoadAssetAtPath<Material>(coatingPath);
            if(!landscapeGlass)
            {
                landscapeGlass=new Material(glass);
                AssetDatabase.CreateAsset(landscapeGlass,coatingPath);
            }
            landscapeGlass.CopyPropertiesFromMaterial(glass);
            // The reference shows individual cells at this glancing incidence. The sky reflection
            // still responds to camera angle, while the direct-sun lobe no longer clips the bank.
            landscapeGlass.SetFloat("_Smoothness",.34f);
            landscapeGlass.SetFloat("_SpecularHighlights",0f);
            landscapeGlass.EnableKeyword("_SPECULARHIGHLIGHTS_OFF");
            EditorUtility.SetDirty(landscapeGlass);
            foreach (var renderer in model.GetComponentsInChildren<MeshRenderer>(true))
            {
                var slots = renderer.sharedMaterials;
                for (int i=0; i<slots.Length; i++)
                    if (slots[i] && mats.TryGetValue(slots[i].name, out var material)) slots[i] = material;
                if (renderer.name == "Field modules and rotating steel")
                {
                    // An existing scene prefab override may still have the old six-slot array.
                    int expected = renderer.GetComponent<MeshFilter>().sharedMesh.subMeshCount;
                    if (expected != 7) throw new InvalidOperationException("Reimport the updated solar FBX to create the landscape glass slot");
                    Array.Resize(ref slots,expected);
                    slots[expected-1]=landscapeGlass;
                }
                renderer.sharedMaterials = slots;
                PrefabUtility.RecordPrefabInstancePropertyModifications(renderer);
            }
            var existing = model.GetComponentInChildren<SolarRowCondition>(true);
            if (existing)
            {
                SetDepositSurface(existing.deposit);
                return existing;
            }
            var hinge = Find(model, "Tracker_01_hinge");
            var axis = Find(hinge, "Tracker_Axis_Point");
            var row = UnityEngine.Object.Instantiate(hinge, model);
            row.name = "PV-R17 bearing axis";
            row.position = hinge.position + model.TransformVector(new Vector3(0,0,-RowDepth));
            var state = row.gameObject.AddComponent<SolarRowCondition>();
            state.foregroundHinge = hinge;
            state.inspectionHinge = row;
            state.localAxis = hinge.InverseTransformPoint(axis.position).normalized;
            state.rest = hinge.localRotation;

            // Actual lower-right, lower-left and upper-right glaze corners of the inner module in the supplied FBX.
            Vector3 corner = new Vector3(.91f,.52f,-1.20f-RowDepth);
            Vector3 across = new Vector3(1.11f,0,.21f);
            Vector3 up = new Vector3(.20f,2.03f,-1.02f);
            Vector3 normal = Vector3.Cross(across,up).normalized;
            var deposit = new GameObject("PV-R17 / module 01 opaque mineral deposit").transform;
            deposit.SetParent(row, false);
            deposit.position = model.TransformPoint(corner + across*.37f + up*.54f + normal*.0015f);
            deposit.rotation = model.rotation * Quaternion.LookRotation(normal,up);
            deposit.gameObject.AddComponent<MeshFilter>();
            deposit.gameObject.AddComponent<MeshRenderer>();
            SetDepositSurface(deposit);
            state.deposit = deposit;
            var tag = GameObject.CreatePrimitive(PrimitiveType.Cube);
            tag.name = "PV-R17 module sign";
            tag.transform.SetParent(model,false);
            tag.transform.localPosition = new Vector3(.83f,.75f,-18.31f);
            tag.transform.localRotation = Quaternion.Euler(0,28,0);
            tag.transform.localScale = new Vector3(.40f,.17f,.018f);
            tag.GetComponent<MeshRenderer>().sharedMaterial = mats["Door reveal"];
            var post = GameObject.CreatePrimitive(PrimitiveType.Cube);
            post.name = "Galvanized sign post";
            post.transform.SetParent(model,false);post.transform.localPosition=new Vector3(.83f,.34f,-18.32f);
            post.transform.localScale=new Vector3(.026f,.68f,.026f);
            post.GetComponent<MeshRenderer>().sharedMaterial=mats["Hot-dip galvanised support"];
            var text = new GameObject("Enamel asset identifier").AddComponent<TextMesh>();
            text.transform.SetParent(model,false);
            text.transform.position=tag.transform.position+tag.transform.forward*.012f;
            text.transform.rotation=tag.transform.rotation*Quaternion.Euler(0,180,0);
            text.anchor=TextAnchor.MiddleCenter;text.alignment=TextAlignment.Center;text.fontSize=72;
            text.characterSize=.0078f; text.text="PV-R17\nMODULE 01";
            AssetDatabase.SaveAssets();
            return state;
        }

        static void SetDepositSurface(Transform deposit)
        {
            const string meshPath = Generated + "PV-R17 deposit.asset";
            var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(meshPath);
            if (!mesh)
            {
                mesh = new Mesh {name="PV-R17 localized residue"};
                AssetDatabase.CreateAsset(mesh,meshPath);
            }
            mesh.Clear();
            mesh.vertices = new[]{new Vector3(-.18f,-.18f,0),new Vector3(.18f,-.18f,0),new Vector3(.18f,.18f,0),new Vector3(-.18f,.18f,0)};
            mesh.uv = new[]{Vector2.zero,Vector2.right,Vector2.one,Vector2.up};
            mesh.triangles = new[]{0,1,2,0,2,3};
            mesh.RecalculateNormals(); mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            const string path = Generated + "PV-R17 mineral residue.mat";
            var material=AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!material)
            {
                material=new Material(Shader.Find("Universal Render Pipeline/Lit"));
                AssetDatabase.CreateAsset(material,path);
            }
            material.SetTexture("_BaseMap",AssetDatabase.LoadAssetAtPath<Texture2D>(Root+"/Textures/PV_deposit.png"));
            material.SetFloat("_AlphaClip",1f); material.SetFloat("_Cutoff",.47f);
            material.SetFloat("_Smoothness",.12f);
            material.EnableKeyword("_ALPHATEST_ON");
            material.SetOverrideTag("RenderType","TransparentCutout");
            material.renderQueue=(int)RenderQueue.AlphaTest;
            EditorUtility.SetDirty(material);
            deposit.GetComponent<MeshFilter>().sharedMesh=mesh;
            deposit.GetComponent<MeshRenderer>().sharedMaterials=new[]{material};
        }

        internal static void ApplyLook(Transform model)
        {
            var sun = RenderSettings.sun;
            if (!sun) sun=UnityEngine.Object.FindObjectsByType<Light>(FindObjectsSortMode.None).FirstOrDefault(l=>l.type==LightType.Directional);
            if (!sun) sun = new GameObject("PV daylight").AddComponent<Light>();
            sun.type=LightType.Directional;
            var source=Find(model,"Sun_direction_end").position-Find(model,"Sun_direction_start").position;
            var heading=Vector3.ProjectOnPlane(source,Vector3.up).normalized;
            const float elevation=36*Mathf.Deg2Rad;
            sun.transform.forward=heading*Mathf.Cos(elevation)-Vector3.up*Mathf.Sin(elevation);
            sun.color=new Color(1f,.966f,.926f);sun.intensity=1.95f;sun.shadows=LightShadows.Soft;
            RenderSettings.sun=sun; RenderSettings.ambientMode=AmbientMode.Flat;
            RenderSettings.ambientLight=new Color(.62f,.68f,.76f)*.93f;
            var sky=AssetDatabase.LoadAssetAtPath<Material>(Generated+"StudySky.mat");
            if (sky) { sky.SetFloat("_Exposure",1.02f); EditorUtility.SetDirty(sky); RenderSettings.skybox=sky; }
        }
    }
}
