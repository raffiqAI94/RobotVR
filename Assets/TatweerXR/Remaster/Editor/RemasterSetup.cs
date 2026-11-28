using UnityEditor;
using UnityEngine;
using TatweerXR.Remaster;

namespace TatweerXR.Remaster.EditorTools
{
    public static class RemasterSetup
    {
        // Names layer 28 "Scenery" in the TagManager (idempotent; refuses to rename a layer already used for something else).
        public static void EnsureLayers()
        {
            var manager = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/TagManager.asset")[0]);
            var layers = manager.FindProperty("layers");
            var slot = layers.GetArrayElementAtIndex(RemasterLayers.Scenery);
            if (slot.stringValue == RemasterLayers.SceneryName) { Debug.Log("Remaster: layer " + RemasterLayers.Scenery + " already Scenery"); return; }
            if (!string.IsNullOrEmpty(slot.stringValue))
                throw new System.InvalidOperationException("Layer " + RemasterLayers.Scenery + " is already named '" + slot.stringValue + "'");
            slot.stringValue = RemasterLayers.SceneryName;
            manager.ApplyModifiedPropertiesWithoutUndo();
            AssetDatabase.SaveAssets();
            Debug.Log("Remaster: layer " + RemasterLayers.Scenery + " named Scenery");
        }

        // EnsureLayers, then the staging build (one Unity start for both).
        public static void SetupAndBuildStaging()
        {
            EnsureLayers();
            RemasterBuild.BuildStaging();
        }
    }
}
