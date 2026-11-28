using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Showcase7
{
    // One reusable physical display follows the active console. All dimensions are in metres.
    internal sealed class FieldDisplay : IDisposable
    {
        sealed class Label
        {
            internal TextMesh text;
            internal Renderer renderer;
            internal float width, height;
        }
        readonly GameObject root;
        readonly Font font;
        readonly Material lettering, surface;
        readonly Label section, title, prompt, feedback;
        readonly Label[] captions = new Label[2];
        readonly GameObject[] buttons = new GameObject[2];
        readonly Renderer[] buttonRenderers = new Renderer[2];
        readonly List<Label> labels = new List<Label>();
        readonly MaterialPropertyBlock tint = new MaterialPropertyBlock();
        readonly Color accent;
        static readonly int Tint = Shader.PropertyToID("_Color");
        int hover = -1;
        int fitFrames;
        public Transform Anchor { get; private set; }

        public FieldDisplay(Material displayMaterial, Material fontMaterial, Color color)
        {
            accent = color;
            root = new GameObject("Active field display");
            surface = displayMaterial;
            font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            lettering = new Material(fontMaterial) { name = "Field lettering (instance)" };
            lettering.mainTexture = font.material.mainTexture;
            Font.textureRebuilt += FontUpdated;
            Quad("Display face", Vector3.zero, new Vector3(2.235f,1.055f,.017f), new Color(.045f,.087f,.105f), false);
            Quad("Status rail",new Vector3(-1.085f,.001f,-.012f),new Vector3(.012f,.96f,.008f),accent,false);
            section = MakeLabel(-1.03f,.472f,2.03f,.064f,accent);
            title = MakeLabel(-1.03f,.368f,2.06f,.116f,Color.white);
            prompt = MakeLabel(-1.03f,.202f,2.04f,.182f,new Color(.93f,.96f,.94f));
            feedback = MakeLabel(-1.03f,-.024f,2.04f,.147f,new Color(.77f,.85f,.84f));
            for (int i=0;i<2;i++)
            {
                float x = i == 0 ? -.534f : .534f;
                buttons[i] = Quad("Choice "+(i+1),new Vector3(x,-.347f,-.026f),new Vector3(1.015f,.211f,.035f),Color.white,true);
                buttonRenderers[i] = buttons[i].GetComponent<Renderer>();
                captions[i] = MakeLabel(x-.459f,-.293f,.917f,.106f,Color.white,-.052f);
            }
        }

        void FontUpdated(Font updated)
        {
            if (updated==font) lettering.mainTexture=font.material.mainTexture;
        }

        GameObject Quad(string name,Vector3 position,Vector3 scale,Color color,bool clickable)
        {
            var obj=GameObject.CreatePrimitive(PrimitiveType.Cube);
            obj.name=name;obj.transform.SetParent(root.transform,false);
            obj.transform.localPosition=position;obj.transform.localScale=scale;
            var collider=obj.GetComponent<Collider>();
            if (!clickable) { collider.enabled=false; UnityEngine.Object.Destroy(collider); }
            var renderer=obj.GetComponent<Renderer>();
            renderer.sharedMaterial=surface;
            renderer.shadowCastingMode=ShadowCastingMode.Off;renderer.receiveShadows=false;
            Colorize(renderer,color);
            return obj;
        }

        void Colorize(Renderer r,Color c)
        {
            tint.Clear();tint.SetColor(Tint,c);r.SetPropertyBlock(tint);
        }

        Label MakeLabel(float x,float y,float width,float height,Color color,float z=-.023f)
        {
            var obj=new GameObject("Display text");obj.transform.SetParent(root.transform,false);
            obj.transform.localPosition=new Vector3(x,y,z);
            var text=obj.AddComponent<TextMesh>();
            text.anchor=TextAnchor.UpperLeft;text.alignment=TextAlignment.Left;
            text.characterSize=.1f;text.fontSize=64;text.font=font;text.richText=false;text.color=color;
            var renderer=obj.GetComponent<MeshRenderer>();renderer.sharedMaterial=lettering;
            renderer.shadowCastingMode=ShadowCastingMode.Off;renderer.receiveShadows=false;
            var label=new Label {text=text,renderer=renderer,width=width,height=height};
            labels.Add(label);return label;
        }

        static string Wrap(string value,int columns)
        {
            var result=new System.Text.StringBuilder();int count=0;
            foreach(string word in value.Split(' '))
            {
                if(count!=0 && count+word.Length+1>columns){result.Append('\n');count=0;}
                if(count>0){result.Append(' ');count++;}
                result.Append(word);count+=word.Length;
            }
            return result.ToString();
        }

        public void Set(Transform console,string top,string name,string body,string help,string a,string b)
        {
            Anchor=console;root.transform.SetParent(console,false);
            root.transform.localPosition=new Vector3(0,1.51f,-.15f);
            root.transform.localRotation=Quaternion.identity;
            section.text.text=top;title.text.text=name;prompt.text.text=Wrap(body,49);feedback.text.text=Wrap(help,57);
            string[] choices={a,b};
            for (int i=0;i<2;i++)
            {
                bool visible=!string.IsNullOrEmpty(choices[i]);
                buttons[i].SetActive(visible);captions[i].text.gameObject.SetActive(visible);
                captions[i].text.text=choices[i]??"";
            }
            hover=-2;Hover(-1);fitFrames=3;Fit();
        }

        public void Fit()
        {
            if(fitFrames<=0)return;
            fitFrames--;
            foreach(var label in labels)
            {
                var size=label.renderer.localBounds.size;
                if(size.x<.0001f || size.y<.0001f) continue;
                float scale=Mathf.Min(label.width/size.x,label.height/size.y);
                label.text.transform.localScale=Vector3.one*scale;
            }
        }

        public int Choice(Collider hit)
        {
            for(int i=0;i<2;i++)if(buttons[i].activeSelf && hit.gameObject==buttons[i])return i;
            return -1;
        }

        public void Hover(int target)
        {
            if(hover==target)return;
            hover=target;
            for (int i=0;i<2;i++) Colorize(buttonRenderers[i],i==target?Color.Lerp(accent,Color.black,.46f):new Color(.15f,.29f,.32f));
        }

        public void Dispose()
        {
            Font.textureRebuilt-=FontUpdated;
            if(root)UnityEngine.Object.Destroy(root);
            if(lettering)UnityEngine.Object.Destroy(lettering);
        }
    }
}
