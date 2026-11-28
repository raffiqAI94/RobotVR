using System;
using UnityEngine;

namespace Tatweer.XR
{
    [Serializable]
    public class TatweerXRConfig
    {
        public string baseUrl = "http://192.168.1.100:8000";
        public string apiToken = "REPLACE_WITH_BACKEND_TOKEN";
        public string sessionId = "tatweer-gitex-quest-01";
        public bool allowLiveRequestButton = false; // FALSE until a trained human supervises real robot integration

        public static TatweerXRConfig Load()
        {
            TextAsset json = Resources.Load<TextAsset>("TatweerXRConfig");
            if (json != null)
            {
                var parsed = JsonUtility.FromJson<TatweerXRConfig>(json.text);
                if (parsed != null) return parsed;
            }
            return new TatweerXRConfig();
        }
    }
}
