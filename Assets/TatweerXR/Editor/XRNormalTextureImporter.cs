#if UNITY_EDITOR
using UnityEditor;

// Ensures generated tangent-space textures are imported as Unity normal maps.
public sealed class XRNormalTextureImporter : AssetPostprocessor
{
    private void OnPreprocessTexture()
    {
        if (assetPath.StartsWith("Assets/TatweerXR/Textures/") && assetPath.EndsWith("_normal.png"))
        {
            var importer = (TextureImporter)assetImporter;
            importer.textureType = TextureImporterType.NormalMap;
            importer.maxTextureSize = 1024;
            importer.mipmapEnabled = true;
        }
    }
}
#endif
