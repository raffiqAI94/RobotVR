using System;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;

namespace TatweerXR.Showcase8
{
    public sealed class BoothTiming
    {
        readonly float[] periods=new float[1024],scratch=new float[1024];
        int count,index;
        float next;
        public float P95 {get;private set;}
        public float P99 {get;private set;}
        public float LatePercent {get;private set;}
        public void Tick(InspectionLedger ledger,string sector,FieldOperator visitor,AdaptiveDetails quality)
        {
            float dt=Time.unscaledDeltaTime*1000;if(dt<=0)return;
            periods[index]=dt;index=(index+1)%periods.Length;count=Math.Min(periods.Length,count+1);
            if(Time.unscaledTime<next)return;next=Time.unscaledTime+4;
            Array.Copy(periods,scratch,count);Array.Sort(scratch,0,count);
            P95=scratch[(int)Math.Ceiling(count*.95)-1];P99=scratch[(int)Math.Ceiling(count*.99)-1];
            float budget=1000f/Mathf.Max(1,quality.RefreshHz);
            int late=0;for(int n=0;n<count;n++)if(scratch[n]>budget*1.10f)late++;
            LatePercent=late*100f/count;
            if(!visitor.HasHeadset)return;
            string path=Path.Combine(ledger.Folder,"headset-timing.csv");
            string header=File.Exists(path)?"":"utc,sector,frames_in_window,refresh_hz,refresh_reported,app_p95_ms,app_p99_ms,above_110pct_budget_percent,app_gpu_peak_ms,detail_level\n";
            string line=string.Format(CultureInfo.InvariantCulture,"{0},{1},{2},{3:F1},{4},{5:F2},{6:F2},{7:F2},{8:F2},{9}\n",FieldFiles.Utc(),sector,count,quality.RefreshHz,quality.RefreshReported,P95,P99,LatePercent,quality.GpuMs,quality.QualityName);
            try{File.AppendAllText(path,header+line);}catch(IOException e){Debug.LogWarning("Headset timing sample: "+e.Message);}
        }
    }
}
