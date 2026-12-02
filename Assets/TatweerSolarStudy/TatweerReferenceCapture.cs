using System;
using System.Collections;
using System.IO;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace TatweerXR.ReferenceStudy
{
    public sealed class TatweerReferenceCapture : MonoBehaviour
    {
        [SerializeField] private Camera associatedCamera;
        [SerializeField] private string sceneId = "03";
        [SerializeField] private string outputSurface = "Simulator player display";
        private bool pending;

        public void Bind(Camera cameraForMetadata)
        {
            associatedCamera = cameraForMetadata;
        }

        [ContextMenu("Save displayed frame and camera record")]
        public void CaptureDisplayedFrame()
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            if (Application.isPlaying && isActiveAndEnabled && !pending && associatedCamera != null)
                StartCoroutine(SaveAtEndOfFrame());
#endif
        }

        private void OnDisable()
        {
            StopAllCoroutines();
            pending = false;
        }

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        [Serializable]
        private class Record
        {
            public string sceneId, sceneName, surface, cameraName, utc, build, unity, colorSpace;
            public Vector3 position;
            public Quaternion rotation;
            public Matrix4x4 projection;
            public Rect cameraPixelRect;
            public float verticalFieldOfView;
            public int width, height, frame;
            public bool stereoCamera;
        }

        private IEnumerator SaveAtEndOfFrame()
        {
            pending = true;
            yield return new WaitForEndOfFrame();
            Texture2D image = null;
            string staging = null;
            try
            {
                image = ScreenCapture.CaptureScreenshotAsTexture();
                if (image == null) throw new IOException("Unity returned no display frame.");
                var camera = associatedCamera;
                var record = new Record
                {
                    sceneId = sceneId, sceneName = SceneManager.GetActiveScene().name,
                    surface = outputSurface, cameraName = camera.name,
                    utc = DateTime.UtcNow.ToString("o"), build = Application.version,
                    unity = Application.unityVersion, colorSpace = QualitySettings.activeColorSpace.ToString(),
                    position = camera.transform.position, rotation = camera.transform.rotation,
                    verticalFieldOfView = camera.fieldOfView, projection = camera.projectionMatrix,
                    cameraPixelRect = camera.pixelRect, stereoCamera = camera.stereoEnabled,
                    width = image.width, height = image.height, frame = Time.frameCount
                };
                string parent = Path.Combine(Application.persistentDataPath, "TatweerLookReview");
                string id = Guid.NewGuid().ToString("N");
                string folder = Path.Combine(parent, id);
                staging = folder + ".partial";
                Directory.CreateDirectory(staging);
                File.WriteAllBytes(Path.Combine(staging, "display.png"), image.EncodeToPNG());
                File.WriteAllText(Path.Combine(staging, "camera.json"), JsonUtility.ToJson(record, true));
                Directory.Move(staging, folder);
                staging = null;
                Debug.Log("Saved TatweerXR display capture to " + folder);
            }
            catch (Exception error)
            {
                Debug.LogException(error);
            }
            finally
            {
                if (image != null) Destroy(image);
                pending = false;
                if (staging != null && Directory.Exists(staging))
                {
                    try { Directory.Delete(staging, true); }
                    catch (IOException cleanupError) { Debug.LogWarning(cleanupError.Message); }
                }
            }
        }
#endif
    }
}
