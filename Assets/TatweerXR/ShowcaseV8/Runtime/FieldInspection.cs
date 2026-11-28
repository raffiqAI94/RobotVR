using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.Rendering;

namespace TatweerXR.Showcase8
{
    public sealed class FieldInspection : IDisposable
    {
        readonly FieldOperator visitor;
        readonly ScenarioDefinition site;
        readonly FieldTablet tablet;
        readonly InspectionCamera camera;
        readonly InstrumentTag tag;
        readonly EquipmentPlacards placards;
        int itinerary=-1;
        readonly LineRenderer marker;
        readonly AdaptiveDetails quality;
        readonly Action nextScene,resetTour;
        readonly string root;
        readonly BoothTiming timing=new BoothTiming();
        readonly List<float> trend=new List<float>(30);
        List<FieldEvent> archived=new List<FieldEvent>();
        EquipmentHit selected;
        public readonly InspectionLedger ledger;
        public readonly EquipmentPicker picker;
        public EquipmentHit Selected=>selected;
        public string Feedback {get;private set;}="Select equipment or its identification plate.";
        public bool TabletVisible=>tablet.Visible;
        public bool LensVisible=>lensOn;
        public FieldAction Page=>tablet.Page;
        int historyIndex,lastDwellId;
        string draft="",noteObservation="";bool digits;
        float tick,streamTick,lensTick,lastVisibleTime;
        bool lensOn,confirmNew;
        float factor=2.5f;
        string frameUtc="",frameSector="",streamError="";
        FieldAction lastDwell;
        float gazeSeconds;
        bool dwellLatch;
        public FieldInspection(FieldOperator visitor,ScenarioDefinition site,AdaptiveDetails quality,
            Material surface,Material text,Material image,Color accent,Action nextScene,Action resetTour,EquipmentPicker scenePicker=null)
        {
            this.visitor=visitor;this.site=site;this.quality=quality;this.nextScene=nextScene;this.resetTour=resetTour;
            root=FieldFiles.Root;FieldFiles.AcquireWriter(root);ledger=new InspectionLedger(root);picker=scenePicker??new EquipmentPicker(quality.environment,site.instruments);
            tag=new InstrumentTag(surface,text);placards=new EquipmentPlacards(site.instruments,surface,text,picker);camera=new InspectionCamera(visitor);tablet=new FieldTablet(surface,text,image,accent);
            var go=new GameObject("Selected inspection point");go.layer=2;marker=go.AddComponent<LineRenderer>();
            marker.useWorldSpace=false;marker.loop=true;marker.positionCount=32;marker.sharedMaterial=surface;
            marker.shadowCastingMode=ShadowCastingMode.Off;marker.receiveShadows=false;
            for(int i=0;i<32;i++){float a=i*Mathf.PI/16;marker.SetPosition(i,new Vector3(Mathf.Cos(a),Mathf.Sin(a),0));}
            marker.enabled=false;
            Debug.Log("Tatweer XR inspection records: "+root);
        }

        public bool Select(Ray ray)
        {
            var hit=picker.Pick(ray,140f);
            if(hit==null){Notify("Aim at visible equipment and select again.");return false;}
            if (!tablet.Visible && tablet.Page == FieldAction.Note && selected?.profile.id == hit.profile.id)
            {
                selected = hit;
                ReopenTablet();
                Show();
                return true;
            }
            visitor.Typing=false;draft="";selected=hit;tag.Place(visitor.view,hit);tag.Sample(hit.profile,Read());int index=Array.IndexOf(site.instruments,hit.profile);if(index>=0)itinerary=index;historyIndex=0;archived.Clear();trend.Clear();lensOn=false;visitor.LensOpen=false;confirmNew=false;
            LoadArchive();marker.enabled=true;Feedback="Selected "+hit.profile.id;tablet.SelectPage(FieldAction.Monitor);
            tablet.Recenter(visitor.view,visitor.HasHeadset);Show();tick=0;
            return true;
        }

        FieldEvent Event(string kind,string detail,string status)
        {
            var p=selected?.profile;
            var obs=p==null?null:ledger.Observation(site.sectorId,p.id);
            return new FieldEvent{kind=kind,asset=p?.id??"",label=p?.label??site.sector,metric=p?.metric??"",
                unit=p?.unit??"",measured=p!=null && p.Measured,reading=Read(),minimum=p?.minimum??0,maximum=p?.maximum??0,
                observation=obs?.id??"",detail=detail,status=status,sector=site.sectorId,
                assetPosition=selected!=null?selected.equipment.bounds.center:Vector3.zero,
                viewpoint=visitor.view.transform.position,direction=visitor.view.transform.forward};
        }
        float Read()
        {
            if(selected==null)return 0;
            var p=selected.profile;
            return p.Sample(ledger.Serviced(site.sectorId,p.id),DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()/1000d);
        }
        public void RecordRoute(string asset,bool correct,string detail)
        {
            try{ledger.Append(new FieldEvent{asset=asset,label="Guided exercise",kind="route",sector=site.sectorId,
                status=correct?"Confirmed":"Retry",detail=detail,viewpoint=visitor.view.transform.position,direction=visitor.view.transform.forward});}
            catch(Exception e){Notify("Route log could not be saved. "+e.Message);}
        }
        public void Notify(string text){Feedback=text;lastVisibleTime=Time.unscaledTime;Show();}
        [Serializable] sealed class ArchivedReviews {public int schema;public string run;public List<FieldEvent> events;}
        DirectoryInfo[] recentVisitors;
        void LoadArchive()
        {
            archived.Clear();
            if(recentVisitors==null)recentVisitors=new DirectoryInfo(Path.Combine(root,"runs")).GetDirectories()
                .Where(x=>x.Name!=ledger.Run.id).OrderByDescending(x=>x.LastWriteTimeUtc).Take(8).ToArray();
            foreach(var d in recentVisitors)
            {
                string file=Path.Combine(d.FullName,"journal.json");if(!File.Exists(file))continue;
                try{
                    var run=JsonUtility.FromJson<InspectionRun>(File.ReadAllText(file));
                    if(run?.events!=null){
                        archived.AddRange(run.events.Where(e=>e.asset==selected.profile.id&&e.sector==site.sectorId));
                        string reviewPath=Path.Combine(root,"reviews",d.Name+".json");
                        if(File.Exists(reviewPath)){
                            var review=JsonUtility.FromJson<ArchivedReviews>(File.ReadAllText(reviewPath));
                            if(review!=null && review.schema==8 && review.run==run.id && review.events!=null)
                                archived.AddRange(review.events.Where(e=>e.kind=="review"&&e.asset==selected.profile.id&&e.sector==site.sectorId));
                        }}
                }catch(IOException){continue;}catch(ArgumentException){continue;}
            }
        }
        List<FieldEvent> History()
        {
            var all=ledger.History(site.sectorId,selected.profile.id);all.AddRange(archived);
            return all.OrderByDescending(e=>e.utc,StringComparer.Ordinal).ToList();
        }
        bool InPhotograph()
        {
            Vector3 delta=selected.point-visitor.view.transform.position;
            if(delta.sqrMagnitude<.0001f)return false;
            Vector3 dir=visitor.view.transform.InverseTransformDirection(delta);
            float tangent=Mathf.Tan((visitor.HasHeadset?68f:visitor.view.fieldOfView)*.5f*Mathf.Deg2Rad);
            if(dir.z<=0||Mathf.Abs(dir.y)>dir.z*tangent*.99f||Mathf.Abs(dir.x)>dir.z*tangent*16/9*.99f)return false;
            var hit=picker.Pick(new Ray(visitor.view.transform.position,delta.normalized),delta.magnitude+.25f);
            return hit!=null && hit.profile.id==selected.profile.id;
        }

        public void Act(FieldAction action)
        {
            try{Perform(action);}catch(Exception e){Feedback="Action failed. "+e.Message;Debug.LogWarning("Tatweer XR: "+e);}
            lastVisibleTime=Time.unscaledTime;Show();tick=0;
        }

        void CloseTablet()
        {
            if (!tablet.Visible) return;
            tablet.Hide();
            tag.Place(visitor.view, null);
            visitor.Typing = false;
            visitor.LensOpen = lensOn = false;
            confirmNew = false;
            lastDwell = FieldAction.None;
            lastDwellId = 0;
            gazeSeconds = 0;
            dwellLatch = false;
            Feedback = visitor.HasHeadset ? "Card closed. Y reopens it." : "Card closed. Tab reopens it.";
        }

        void ReopenTablet()
        {
            tablet.Recenter(visitor.view, visitor.HasHeadset);
            tag.Place(visitor.view, selected);
            if (selected != null) tag.Sample(selected.profile, Read());
            visitor.Typing = tablet.Page == FieldAction.Note;
            Feedback = visitor.Typing ? "Continue your inspection note." : selected == null
                ? "Select equipment or its identification plate." : "Selected " + selected.profile.id;
        }

        public void RefreshTabletPose()
        {
            if (tablet.Visible) tablet.Recenter(visitor.view, visitor.HasHeadset);
        }

        byte[] CaptureEvidence()
        {
            // Include the selected tag in the evidence even when the operator has dismissed the card.
            bool restoreHidden = !tablet.Visible;
            try
            {
                if (restoreHidden)
                {
                    tag.Place(visitor.view, selected);
                    tag.Sample(selected.profile, Read());
                }
                return camera.Photo(true);
            }
            finally { if (restoreHidden) tag.Place(visitor.view, null); }
        }

        void Perform(FieldAction action)
        {
            if(action==FieldAction.ResizeTablet){tablet.ToggleSize();return;}
            if (action == FieldAction.Close) { CloseTablet(); return; }
            if (action == FieldAction.Hide)
            {
                if (tablet.Visible) CloseTablet(); else ReopenTablet();
                return;
            }
            if(action==FieldAction.VisitAsset || action==FieldAction.PriorAsset)
            {
                int total=site.instruments.Length;
                itinerary=(itinerary+(action==FieldAction.VisitAsset?1:-1)+total)%total;
                var item=site.instruments[itinerary];
                visitor.Warp(item.landing,item.aim);visitor.FocusOn(item.aim);
                var eye=visitor.view.transform.position;
                if(!Select(new Ray(eye,(item.aim-eye).normalized))) Feedback="At "+item.id+". Select the equipment in view.";
                return;
            }
            if(action==FieldAction.Next){visitor.Typing=false;nextScene();return;}
            if(action==FieldAction.Guide){visitor.Typing=false;tablet.Hide();resetTour();return;}
            if(action==FieldAction.Travel){visitor.smoothXRTravel=!visitor.smoothXRTravel;Feedback=visitor.smoothXRTravel?"Smooth walking enabled.":"Station teleport enabled.";return;}
            if(action==FieldAction.Reset){factor=2.5f;lensOn=false;visitor.LensOpen=false;visitor.ResetZoom();Feedback="Zoom reset.";return;}
            if(action==FieldAction.Report){string path=ledger.Export();Feedback="Report and CSV saved for visitor "+ledger.Run.id.Substring(0,8);Debug.Log(path);return;}
            if(action==FieldAction.NewVisitor){confirmNew=true;tablet.SelectPage(FieldAction.Tools);Feedback="Archive this visitor and start a new session?";return;}
            if(action==FieldAction.Cancel){confirmNew=false;Feedback="Current visitor retained.";return;}
            if(action==FieldAction.Confirm && confirmNew)
            {
                ledger.Handover();recentVisitors=null;visitor.Typing=false;draft="";selected=null;itinerary=-1;tag.Place(visitor.view,null);marker.enabled=false;lensOn=false;visitor.LensOpen=false;confirmNew=false;
                archived.Clear();trend.Clear();frameUtc="";frameSector="";tablet.Hide();resetTour();
                Feedback="New visitor session started.";return;
            }
            if(action==FieldAction.Monitor||action==FieldAction.History||action==FieldAction.ServicePage||action==FieldAction.Tools)
            {
                visitor.Typing=false;tablet.SelectPage(action);confirmNew=false;historyIndex=0;if(action==FieldAction.History&&selected!=null)LoadArchive();return;
            }
            if(selected==null){Feedback="Select equipment or a marked identification plate first.";return;}
            var p=selected.profile;var obs=ledger.Observation(site.sectorId,p.id);
            if(action==FieldAction.Note)
            {
                if(obs==null){Feedback="Log an observation before adding a note.";return;}
                draft="";noteObservation=obs.id;digits=false;visitor.Typing=true;lensOn=false;visitor.LensOpen=false;tablet.SelectPage(FieldAction.Note);
                Feedback=visitor.HasHeadset?"Point at a letter and squeeze the trigger.":"Type your finding, then Enter to save.";return;
            }
            if(action==FieldAction.Digits){digits=!digits;return;}
            if(action==FieldAction.Space||action==FieldAction.TypeChar||action==FieldAction.Backspace){
                if(action==FieldAction.Backspace){if(draft.Length>0)draft=draft.Substring(0,draft.Length-1);}
                else if(draft.Length<180)draft+=action==FieldAction.Space?" ":tablet.TypedKey;return;}
            if(action==FieldAction.CancelNote){draft="";visitor.Typing=false;tablet.SelectPage(FieldAction.History);Feedback="Note cancelled.";return;}
            if(action==FieldAction.SaveNote){
                if(obs==null||string.IsNullOrWhiteSpace(draft)){Feedback="Enter a finding first.";return;}
                var note=Event("note",draft.Trim(),"Inspector note");note.observation=noteObservation;ledger.Append(note);draft="";visitor.Typing=false;
                tablet.SelectPage(FieldAction.History);historyIndex=0;Feedback="Note added to "+p.id;return;}
            if(action==FieldAction.Previous || action==FieldAction.Following){historyIndex+=action==FieldAction.Previous?-1:1;return;}
            if(action==FieldAction.Focus)
            {
                if(visitor.HasHeadset){lensOn=true;visitor.LensOpen=true;tablet.SelectPage(FieldAction.Monitor);tablet.Recenter(visitor.view,true);}
                else{visitor.FocusOn(selected.point);tablet.Recenter(visitor.view,false);}
                Feedback="Focused on "+p.id;return;
            }
            if(action==FieldAction.Lens)
            {
                lensOn=!lensOn;visitor.LensOpen=lensOn;if(lensOn){tablet.SelectPage(FieldAction.Monitor);tablet.Recenter(visitor.view,visitor.HasHeadset);lensTick=0;}
                Feedback=lensOn?"Magnifier open.":"Magnifier closed.";return;
            }
            if(action==FieldAction.Log)
            {
                var record=Event("observation",p.Measured?p.check:"Visual observation of "+p.label,"");
                record.status=!p.Measured?"Visual review":p.InRange(record.reading)?"In range":"Outside range";
                ledger.Append(record);Feedback="Observation "+record.id.Substring(0,8)+" saved. Snapshot available.";return;
            }
            if(obs==null){Feedback="Log this asset before capturing evidence or starting maintenance.";return;}
            if(action==FieldAction.Photo)
            {
                if(!InPhotograph()){Feedback="Look back at the selected surface before capturing.";return;}
                var e=Event("evidence","Operator viewpoint captured at 1280 × 720.","Attached");
                ledger.Attach(obs,e,CaptureEvidence());Feedback="Photo attached to "+p.id+" / "+obs.id.Substring(0,8);return;
            }
            if(!p.Measured){Feedback="This scenery item supports visual inspection and evidence.";return;}
            if(ledger.Has(obs.id,"validation")&&ledger.Run.events.Exists(e=>e.observation==obs.id&&e.kind=="validation"&&e.status=="Verified"))
            {Feedback="This work order is verified. Log a new observation to reopen.";return;}
            if(action==FieldAction.Diagnose)
            {
                if(ledger.Has(obs.id,"diagnosis")){Feedback="Diagnosis already recorded for this work order.";return;}
                var e=Event("diagnosis",p.check,"");e.status=p.InRange(e.reading)?"Preventive check":"Attention required";
                e.detail+=" Reference "+p.Range+". Observed "+p.Format(e.reading)+". "+p.task;
                ledger.Append(e);Feedback="Diagnosis saved. Work order "+obs.id.Substring(0,8)+" open.";return;
            }
            if(action==FieldAction.Service)
            {
                if(!ledger.Has(obs.id,"diagnosis")){Feedback="Run the diagnostic check first.";return;}
                if(ledger.Has(obs.id,"service")){Feedback="Service already recorded. Validate the new reading.";return;}
                ledger.Append(Event("service",p.task+" Pre-service reading retained.","Awaiting recheck"));
                Feedback="Simulated service completed. Take a fresh validation reading.";return;
            }
            if(action==FieldAction.Verify)
            {
                var service=ledger.Run.events.FindLast(e=>e.kind=="service"&&e.observation==obs.id);
                if(service==null){Feedback="Record the service action first.";return;}
                if(!ledger.Has(obs.id,"evidence")){Feedback="Attach a photo for this observation before validation.";return;}
                if(!ledger.EvidenceIntact(obs)){Feedback="The saved evidence does not match this observation. Log a new inspection and take a new photo.";return;}
                if((DateTime.UtcNow-DateTime.Parse(service.utc,null,DateTimeStyles.RoundtripKind)).TotalSeconds<2)
                {Feedback="Allow two seconds for a fresh sample.";return;}
                var check=Event("validation","Independent post-service sample. Reference "+p.Range+".","");
                check.status=p.InRange(check.reading)?"Verified":"Still outside range";ledger.Append(check);
                Feedback=check.status+" · "+p.Format(check.reading);return;
            }
        }

        void Show()
        {
            if(!tablet.Visible)return;
            var p=selected?.profile;var obs=p==null?null:ledger.Observation(site.sectorId,p.id);
            string title=p?.label??site.sector, id=site.sector+"   /   "+(p?.id??"Field tools")+"   /   SIMULATION";
            string value="",desc="",sub="";
            float? rangePosition=null;
            if(tablet.Page==FieldAction.Note){value=draft.Length==0?"Enter an inspection note":draft;}
            else if(tablet.Page==FieldAction.Tools)
            {
                value=confirmNew?"Start a new visitor?":"Visitor "+ledger.Run.id.Substring(0,8);
                desc=confirmNew?"The current report will be archived.":(visitor.HasHeadset?"Trigger selects. Right grip logs. A captures, B magnifies. X changes scene. Y opens the tablet.":"Click or E selects. I logs, C captures, Z magnifies. F focuses, R resets, N changes scene, Tab toggles this tablet.");
                sub=confirmNew?"Previous reports remain available to the observer.":"Station travel is available from the route consoles.";
            }
            else if(p==null){value="Select a physical asset";desc="Point at equipment or its identification plate to open its logbook.";sub="Choose Tools for session reports and visitor handover.";}
            else if(tablet.Page==FieldAction.History)
            {
                var records=History();historyIndex=Mathf.Clamp(historyIndex,0,Math.Max(0,records.Count-1));
                if(records.Count>0){var e=records[historyIndex];value=(historyIndex+1)+" / "+records.Count+"    "+e.kind.ToUpperInvariant()+"    "+e.status;
                    desc=e.detail;sub=e.utc.Substring(0,19).Replace('T',' ')+" UTC  ·  "+(string.IsNullOrEmpty(e.observation)?"Route":e.observation.Substring(0,8));}
                else{value="Service history";desc=p.prior;sub="Scenario background record · No visitor entries yet.";}
            }
            else if(tablet.Page==FieldAction.ServicePage)
            {
                value=obs==null?"Log an observation to open a work order":"Work order "+obs.id.Substring(0,8);
                desc=p.check;sub=p.Measured?p.task:"Visual review only.";
                if(obs!=null){var last=ledger.Run.events.FindLast(e=>e.observation==obs.id);sub=(last?.status??"")+"   /   "+sub;}
            }
            else
            {
                float sample=Read();
                if(p.Measured)rangePosition=(sample-p.minimum)/(p.maximum-p.minimum);
                value=p.Measured?p.metric+"   "+p.Format(sample):"Visual inspection";
                var last=ledger.History(site.sectorId,p.id).LastOrDefault()??archived.OrderByDescending(e=>e.utc,StringComparer.Ordinal).FirstOrDefault();
                desc=p.Measured?"Reference "+p.Range+"   /   "+(p.InRange(sample)?"In range":"Outside range"):p.check;
                sub=last!=null?"Latest "+last.kind+" · "+last.status+" · "+(last.detail??""):"Prior service · "+p.prior;
            }
            bool showLens=lensOn&&tablet.Page==FieldAction.Monitor;
            tablet.UpdateText(title,id,value,desc,sub,Feedback,showLens,rangePosition);
            if(tablet.Page==FieldAction.Note){tablet.NoteKeyboard(digits);}
            else if(tablet.Page==FieldAction.Tools){
                if(confirmNew){tablet.Key(0,FieldAction.Confirm,"Start visitor");tablet.Key(1,FieldAction.Cancel,"Cancel");}
                else {tablet.Key(0,FieldAction.Report,"Export report");tablet.Key(1,FieldAction.NewVisitor,"New visitor");tablet.Key(2,FieldAction.Next,"Next scenario");tablet.Key(3,FieldAction.Guide,"Briefing");
                    tablet.Key(4,FieldAction.PriorAsset,"Prev asset");tablet.Key(5,FieldAction.VisitAsset,"Next asset");tablet.Key(6,FieldAction.Travel,"Walk mode");tablet.Key(7,FieldAction.Close,"Hide");}
            }else if(tablet.Page==FieldAction.History){
                tablet.Key(0,FieldAction.Previous,"Newer");tablet.Key(1,FieldAction.Following,"Older");tablet.Key(2,FieldAction.Report,"Export report");tablet.Key(3,FieldAction.Note,"Add note");
            }else if(tablet.Page==FieldAction.ServicePage){
                tablet.Key(0,FieldAction.Diagnose,"Diagnose");tablet.Key(1,FieldAction.Service,"Service");tablet.Key(2,FieldAction.Verify,"Validate");tablet.Key(3,FieldAction.Photo,"Snapshot");
            }else{tablet.Key(0,FieldAction.Log,"Log reading");tablet.Key(1,FieldAction.Photo,"Snapshot");tablet.Key(2,FieldAction.Lens,showLens?"Close lens":"Magnifier");tablet.Key(3,FieldAction.Close,"Hide");tablet.Key(4,FieldAction.Focus,"Focus");tablet.Key(5,FieldAction.Reset,"Reset zoom");tablet.Key(6,FieldAction.VisitAsset,"Next asset");tablet.Key(7,FieldAction.Note,"Add note");}
            tablet.FinishUpdate();
        }

        public bool Input(Ray ray) => Input(ray, visitor.Activate);

        public bool Input(Ray ray, bool activate)
        {
            if (visitor.ClosePressed || visitor.DetailsPressed)
            {
                Act(visitor.ClosePressed ? FieldAction.Close : FieldAction.Hide);
                return true;
            }
            var target = tablet.Hit(ray, out var point);
            if (activate && target == FieldAction.Close) { Act(target); return true; }
            if(visitor.NextPressed){Act(FieldAction.Next);return true;}
            if(visitor.LogPressed)Act(FieldAction.Log);
            if(visitor.SnapPressed)Act(FieldAction.Photo);
            if(visitor.FocusPressed)Act(FieldAction.Focus);
            if(visitor.ResetPressed)Act(FieldAction.Reset);
            if(visitor.LensPressed)Act(FieldAction.Lens);
            factor=Mathf.Clamp(factor+visitor.ZoomStep,1.5f,6);
            if (visitor.FocusPressed || visitor.LensPressed) target = tablet.Hit(ray, out point);
            if(target==FieldAction.None){lastDwell=FieldAction.None;gazeSeconds=0;dwellLatch=false;return false;}
            visitor.Highlight(target!=FieldAction.Block,point,true);
            if(activate&&target!=FieldAction.Block){Act(target);return true;}
            if(target!=lastDwell||tablet.HitId!=lastDwellId){lastDwell=target;lastDwellId=tablet.HitId;gazeSeconds=0;dwellLatch=false;}
            if(visitor.HasHeadset&&!visitor.HasTrackedPointer&&!dwellLatch && target!=FieldAction.Block){
                gazeSeconds+=Time.unscaledDeltaTime;if(gazeSeconds>=1.5f){dwellLatch=true;Act(target);}}
            return true;
        }
        public void Tick()
        {
            timing.Tick(ledger,site.sectorId,visitor,quality);tablet.Fit();tag.Place(visitor.view,tablet.Visible?selected:null);
            if(selected!=null){
                float distance=Vector3.Distance(visitor.view.transform.position,selected.point);
                marker.transform.position=selected.point-visitor.view.transform.forward*.018f;
                marker.transform.rotation=visitor.view.transform.rotation;
                float size=Mathf.Clamp(distance*.012f,.037f,.37f);marker.transform.localScale=Vector3.one*size;
                marker.startWidth=marker.endWidth=Mathf.Max(.004f,size*.065f);
            }
            float now=Time.unscaledTime;
            if(lensOn && tablet.Visible && selected!=null && tablet.Page==FieldAction.Monitor && now>=lensTick){
                lensTick=now+(visitor.HasHeadset?.3f:.15f);
                try{tablet.Frame(camera.Lens(selected.point,factor));}catch(Exception e){lensOn=false;visitor.LensOpen=false;Notify(e.Message);}}
            if(now<tick)return;tick=now+1;
            if(selected!=null)tag.Sample(selected.profile,Read());
            if(selected?.profile.Measured==true){trend.Add(Read());if(trend.Count>30)trend.RemoveAt(0);}
            try
            {
                string request=Path.Combine(root,"watch.active");
                if(now>=streamTick && File.Exists(request) && (DateTime.UtcNow-File.GetLastWriteTimeUtc(request)).TotalSeconds<16)
                {
                    streamTick=now+(visitor.HasHeadset && quality.FrameMs>14?2.5f:1f);
                    try{string requestedRun=ledger.Run.id;camera.Preview(bytes=>{
                        if(requestedRun!=ledger.Run.id)return;
                        FieldFiles.Write(Path.Combine(root,"live.jpg"),bytes);frameUtc=FieldFiles.Utc();frameSector=site.sectorId;streamError="";
                    },reason=>streamError=reason);}
                    catch(Exception e){streamError="Preview unavailable: "+e.Message;streamTick=now+8;}
                }
                var p=selected?.profile;
                var view=new LiveView{revision=ledger.Run.events.Count,utc=FieldFiles.Utc(),run=ledger.Run.id,sector=site.sectorId,asset=p?.id??"",label=p?.label??"",
                    metric=p?.metric??"",unit=p?.unit??"",reading=Read(),measured=p?.Measured??false,minimum=p?.minimum??0,maximum=p?.maximum??0,
                    status=p==null?"Exploring":!p.Measured?"Visual only":p.InRange(Read())?"In range":"Outside range",
                    detail=string.IsNullOrEmpty(streamError)?Feedback:streamError,frameUtc=frameUtc,frameSector=frameSector,quality=quality.QualityName,
                    device=SystemInfo.deviceModel,headset=visitor.HasHeadset,frameMs=quality.FrameMs,gpuMs=quality.GpuMs,refreshHz=quality.RefreshHz,p95Ms=timing.P95,p99Ms=timing.P99,latePercent=timing.LatePercent,refreshReported=quality.RefreshReported,
                    viewpoint=visitor.view.transform.position,direction=visitor.view.transform.forward,catalog=site.instruments,trend=trend.ToArray()};
                FieldFiles.Text(Path.Combine(root,"live.json"),JsonUtility.ToJson(view));
            }
            catch(IOException e){Feedback="Storage unavailable. "+e.Message;}
            Show();
        }
        public void TypeNote(string value)
        {
            if(!visitor.Typing||tablet.Page!=FieldAction.Note||string.IsNullOrEmpty(value))return;
            foreach(char c in value)if(!char.IsControl(c)&&draft.Length<180)draft+=c;
            Show();
        }
        public void DesktopCue()
        {
            if(visitor.HasHeadset)return;
            var ev=UnityEngine.Event.current;
            if(visitor.Typing && ev.type==EventType.KeyDown)
            {
                if(ev.keyCode==KeyCode.Return||ev.keyCode==KeyCode.KeypadEnter)Act(FieldAction.SaveNote);
                else if(ev.keyCode==KeyCode.Backspace)Act(FieldAction.Backspace);
                else if(!char.IsControl(ev.character)&&ev.character!=0)TypeNote(ev.character.ToString());
                ev.Use();
            }
            float scale=Mathf.Clamp(Screen.height/820f,.75f,1.8f);
            var style=new GUIStyle(GUI.skin.box){alignment=TextAnchor.MiddleLeft,fontSize=Mathf.RoundToInt(15*scale),wordWrap=true};
            string hint=Time.unscaledTime-lastVisibleTime<6?Feedback:"Space/Ctrl look   PgUp/PgDn height   Click/E select   I log   C photo   Z lens   Tab tools   Esc close";
            GUI.Box(new Rect(14*scale,Screen.height-52*scale,Mathf.Min(850*scale,Screen.width-28*scale),39*scale),"  "+hint,style);
            GUI.Label(new Rect(Screen.width*.5f-6,Screen.height*.5f-10,16,20),"+");
        }
        public void Dispose(){tablet.Dispose();camera.Dispose();tag.Dispose();placards.Dispose();if(marker)UnityEngine.Object.Destroy(marker.gameObject);}
    }
}
