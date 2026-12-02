using System;
using System.Collections;
using System.Globalization;
using System.IO;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Gitex
{
    // Optical calibration in a standalone player. The mounted, streamed operator cameras have their own calibration.
    public sealed class SolarReviewRun : MonoBehaviour
    {
        [Serializable] class Record
        {
            public string surface = "Solar optical calibration / Unity standalone player display";
            public string unity, graphics, build, utc, pipeline;
            public Vector3 position;
            public Quaternion rotation;
            public Matrix4x4 projection;
            public int width, height, frame;
            public float verticalFov, cameraHeight, sunIntensity, skyExposure;
            public Vector3 sunDirection;
        }

        static string Option(string key)
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, key);
            return i >= 0 && i + 1 < args.Length ? args[i + 1] : null;
        }

        IEnumerator Start()
        {
            string output = Option("-solarReviewOut");
            if (string.IsNullOrEmpty(output)) yield break;
            Directory.CreateDirectory(output);
            var cam = GetComponent<Camera>();
            cam.usePhysicalProperties = false;
            cam.fieldOfView = 2f * Mathf.Atan(255.5f / 374.58f) * Mathf.Rad2Deg;
            // Retain stable resolution while iterating the production pipeline.
            Screen.SetResolution(1024, 511, false);
            Application.targetFrameRate = 45;
            var sun = RenderSettings.sun;
            if (float.TryParse(Option("-solarElevation"), NumberStyles.Float, CultureInfo.InvariantCulture, out float elevation))
            {
                Vector3 heading=Vector3.ProjectOnPlane(sun.transform.forward,Vector3.up).normalized;
                sun.transform.forward = heading * Mathf.Cos(elevation * Mathf.Deg2Rad) - Vector3.up * Mathf.Sin(elevation * Mathf.Deg2Rad);
            }
            if (float.TryParse(Option("-solarSun"), NumberStyles.Float, CultureInfo.InvariantCulture, out float direct)) sun.intensity = direct;
            if (float.TryParse(Option("-solarSky"), NumberStyles.Float, CultureInfo.InvariantCulture, out float sky)) RenderSettings.skybox.SetFloat("_Exposure", sky);
            if (float.TryParse(Option("-solarAmbient"), NumberStyles.Float, CultureInfo.InvariantCulture, out float ambient)) RenderSettings.ambientLight *= ambient;
            for (int i=0; i<25; i++) yield return null;
            Debug.Log("Solar reference camera " + cam.transform.position + " forward " + cam.transform.forward + " lens " + cam.fieldOfView);
            foreach (var renderer in FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
                Debug.Log("Solar renderer " + renderer.name + " bounds " + renderer.bounds + " first surface " + renderer.sharedMaterial.name);
            foreach (var item in FindObjectsByType<Transform>(FindObjectsSortMode.None))
                if (item.name.Contains("hinge") || item.name.Contains("Point") || item.name.Contains("Camera")) Debug.Log("Solar marker " + item.name + " " + item.position);
            yield return Save(output, "locked", cam);
            Vector3 start = transform.position;
            Vector3 forward = Vector3.ProjectOnPlane(transform.forward, Vector3.up).normalized;
            Vector3 right = Vector3.Cross(Vector3.up, forward).normalized;
            for (int i=1; i<=40; i++)
            {
                transform.position = start + (right * .38f + forward * .49f) * (i / 40f);
                yield return null;
            }
            yield return Save(output, "lateral", cam);
            var row = FindFirstObjectByType<SolarRowCondition>();
            if (row)
            {
                var frame = row.transform.root;
                transform.position = frame.TransformPoint(new Vector3(-.05f,1.05f,-16.80f));
                transform.LookAt(row.deposit);
                cam.fieldOfView=20f;
                GitexClock.Reset("normal");
                yield return null;
                yield return Save(output, "ptz-clean", cam);
                GitexClock.Reset("changed");
                yield return null;
                yield return Save(output, "ptz-deposit", cam);
            }
            Application.Quit();
        }

        IEnumerator Save(string dir, string label, Camera cam)
        {
            yield return new WaitForEndOfFrame();
            var image = ScreenCapture.CaptureScreenshotAsTexture();
            if (!image) throw new IOException("Solar player returned no displayed frame");
            File.WriteAllBytes(Path.Combine(dir, label + ".png"), image.EncodeToPNG());
            var record = new Record {
                unity = Application.unityVersion, build = Application.buildGUID, graphics = SystemInfo.graphicsDeviceName,
                utc = DateTime.UtcNow.ToString("o"), pipeline = GraphicsSettings.currentRenderPipeline.name,
                width = image.width, height = image.height, sunDirection=RenderSettings.sun.transform.forward, frame=Time.frameCount, position = transform.position,
                rotation = transform.rotation, verticalFov = cam.fieldOfView, projection = cam.projectionMatrix,
                cameraHeight = transform.position.y, sunIntensity = RenderSettings.sun.intensity,
                skyExposure = RenderSettings.skybox.GetFloat("_Exposure")
            };
            File.WriteAllText(Path.Combine(dir, label + ".json"), JsonUtility.ToJson(record, true));
            Destroy(image);
        }
    }
}
