using UnityEngine;
namespace Tatweer.XR
{
    public class BillboardText : MonoBehaviour
    {
        private void LateUpdate()
        {
            Camera cam = Camera.main;
            if (cam != null)
            {
                Vector3 away = transform.position - cam.transform.position;
                if (away.sqrMagnitude > 0.05f) transform.rotation = Quaternion.LookRotation(away.normalized, Vector3.up);
            }
        }
    }
}
