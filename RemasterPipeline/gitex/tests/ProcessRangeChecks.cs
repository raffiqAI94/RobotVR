using System;
using TatweerXR.Gitex;
using UnityEngine;

static class ProcessRangeChecks
{
    static int count;
    public static void Main()
    {
        void Edge(string label,Vector2 p,Vector2 q,float expected)
        {
            float value=GitexProximity.EdgeDistance(new Vector2(-.43186f,.583f),new Vector2(.43186f,.583f),Vector2.up,p,q);
            if(Math.Abs(value-expected)>.0001f)throw new Exception(label+" got "+value);
            count++;
        }
        Edge("0.50 m from nose edge",new Vector2(-.7f,1.083f),new Vector2(.7f,1.083f),.5f);
        Edge("grazing near corner",new Vector2(.73186f,.983f),new Vector2(.8f,1.4f),.5f);
        Edge("footprint penetration",new Vector2(0,.43f),new Vector2(0,.68f),0);
        Edge("ignore line behind sector",new Vector2(-1,-1),new Vector2(1,-1),-1);
        Edge("parallel in range",new Vector2(-.05f,.783f),new Vector2(.05f,.783f),.2f);
        Edge("parallel farther away",new Vector2(-2f,2.583f),new Vector2(2f,2.583f),2f);
        Edge("outside footprint side",new Vector2(.93186f,.583f),new Vector2(1.5f,.583f),.5f);
        Edge("misses lateral corner",new Vector2(-.73186f,.983f),new Vector2(-1f,1.5f),.5f);
        Edge("enters from opposite endpoint",new Vector2(0,.68f),new Vector2(0,.43f),0);
        foreach(var yaw in new[]{90f,180f,270f}){
            float rad=yaw*(float)Math.PI/180; float co=(float)Math.Cos(rad),si=(float)Math.Sin(rad);
            Vector2 Rotate(Vector2 v)=> new Vector2(v.x*co+v.y*si,-v.x*si+v.y*co);
            float value=GitexProximity.EdgeDistance(Rotate(new Vector2(-.43186f,.583f)),Rotate(new Vector2(.43186f,.583f)),
                Rotate(Vector2.up),Rotate(new Vector2(-.7f,1.083f)),Rotate(new Vector2(.7f,1.083f)));
            if(Math.Abs(value-.5f)>.0001f)throw new Exception("Body-relative range at "+yaw);
            count++;
        }
        Console.WriteLine(count+" simulator proximity range checks passed");
    }
}
