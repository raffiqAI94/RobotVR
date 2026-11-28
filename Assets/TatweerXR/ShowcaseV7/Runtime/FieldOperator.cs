using System;
using UnityEngine;
using UnityEngine.XR;
using XRUse = UnityEngine.XR.CommonUsages;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

namespace TatweerXR.Showcase7
{
    [DefaultExecutionOrder(-40)]
    [DisallowMultipleComponent]
    public sealed class FieldOperator : MonoBehaviour
    {
        public Camera view;
        public Material pointerMaterial;
        public bool smoothXRTravel;
        public Vector3 overview, focus, entrance;
        CharacterController body;
        Vector3 landing, lookAt;
        float yaw, pitch, verticalSpeed;
        bool headset, snapped, wasTrigger, wasPrimary, wasSecondary, aerial;
        float floorOffset;
        UnityEngine.XR.InputDevice hand;
        LineRenderer rayLine;
        GameObject aimDot;
        public bool Activate {get;private set;}
        public int Shortcut {get;private set;}
        public bool ReturnToStation {get;private set;}
        public Ray Aim {get;private set;}
        public bool HasHeadset => headset;
        public bool HasTrackedPointer => IsTracked(hand);

        void Awake()
        {
            body=gameObject.AddComponent<CharacterController>();
            body.height=1.76f;body.radius=.245f;body.center=new Vector3(0,.88f,0);
            body.stepOffset=.26f;body.minMoveDistance=0;body.skinWidth=.035f;
            landing=entrance;lookAt=entrance+Vector3.forward*3;
            CreatePointer();Warp(landing,lookAt);
        }

        void CreatePointer()
        {
            var laser=new GameObject("Controller pointer");laser.transform.SetParent(transform,false);
            rayLine=laser.AddComponent<LineRenderer>();rayLine.positionCount=2;
            rayLine.startWidth=.004f;rayLine.endWidth=.009f;rayLine.useWorldSpace=true;
            rayLine.sharedMaterial=pointerMaterial;rayLine.enabled=false;rayLine.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            aimDot=GameObject.CreatePrimitive(PrimitiveType.Sphere);aimDot.name="Selection point";
            aimDot.transform.SetParent(transform,false);aimDot.transform.localScale=Vector3.one*.027f;
            var col=aimDot.GetComponent<Collider>();col.enabled=false;Destroy(col);
            var renderer=aimDot.GetComponent<Renderer>();renderer.sharedMaterial=pointerMaterial;
            renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
            aimDot.SetActive(false);
        }

        void OnEnable(){Application.onBeforeRender+=LateTracking;}
        void OnDisable(){Application.onBeforeRender-=LateTracking;}
        void LateTracking(){if(headset && view) ApplyHead();}
        static bool IsTracked(UnityEngine.XR.InputDevice d)
        {
            return d.isValid && (!d.TryGetFeatureValue(XRUse.isTracked,out bool tracked)||tracked);
        }
        bool ApplyHead()
        {
            var eye=InputDevices.GetDeviceAtXRNode(XRNode.CenterEye);
            if(!IsTracked(eye) || !eye.TryGetFeatureValue(XRUse.deviceRotation,out var rot) ||
                !eye.TryGetFeatureValue(XRUse.devicePosition,out var pos)) return false;
            var subsystem=eye.subsystem;
            var mode=subsystem!=null?subsystem.GetTrackingOriginMode():TrackingOriginModeFlags.Unknown;
            floorOffset=(mode & (TrackingOriginModeFlags.Floor|TrackingOriginModeFlags.Unbounded))!=0?0:1.66f;
            view.transform.localPosition=pos+Vector3.up*floorOffset;view.transform.localRotation=rot;
            return true;
        }

        public void Warp(Vector3 point,Vector3 face)
        {
            landing=point;lookAt=face;aerial=false;body.enabled=false;
            if(!headset){view.transform.localPosition=Vector3.up*1.66f;view.transform.localRotation=Quaternion.identity;view.fieldOfView=65;}
            else ApplyHead();
            var direction=face-point;direction.y=0;
            float desired=Mathf.Atan2(direction.x,direction.z)*Mathf.Rad2Deg;
            Vector3 headForward=view.transform.localRotation*Vector3.forward;
            float headYaw=headset?Mathf.Atan2(headForward.x,headForward.z)*Mathf.Rad2Deg:0;
            yaw=desired-headYaw;pitch=0;transform.rotation=Quaternion.Euler(0,yaw,0);
            Vector3 offset=transform.rotation*Vector3.ProjectOnPlane(view.transform.localPosition,Vector3.up);
            transform.position=point+Vector3.up*.045f-offset;
            verticalSpeed=0;FitBody();body.enabled=true;
        }

        void FitBody()
        {
            var p=view.transform.localPosition;float height=Mathf.Clamp(p.y+.09f,.65f,2.2f);
            body.height=height;body.center=new Vector3(p.x,height*.5f,p.z);
        }

        void Overview()
        {
            if(headset)return;
            aerial=true;body.enabled=false;transform.position=overview;var d=(focus-overview).normalized;
            yaw=Mathf.Atan2(d.x,d.z)*Mathf.Rad2Deg;pitch=-Mathf.Asin(d.y)*Mathf.Rad2Deg;
            view.transform.localPosition=Vector3.zero;view.fieldOfView=40;
        }

        void Move(Vector2 axis,float speed)
        {
            Vector3 f=Vector3.ProjectOnPlane(view.transform.forward,Vector3.up).normalized;
            Vector3 r=Vector3.Cross(Vector3.up,f);
            verticalSpeed=body.isGrounded?-1.1f:Mathf.Max(-12,verticalSpeed-9.81f*Time.deltaTime);
            body.Move((Vector3.ClampMagnitude(axis.x*r+axis.y*f,1)*speed+Vector3.up*verticalSpeed)*Time.deltaTime);
        }

        void Update()
        {
            Activate=false;Shortcut=-1;ReturnToStation=false;
            var eye=InputDevices.GetDeviceAtXRNode(XRNode.CenterEye);
            bool hasPose=IsTracked(eye)&&eye.TryGetFeatureValue(XRUse.deviceRotation,out _);
            if(!headset && hasPose && XRSettings.isDeviceActive){headset=true;ApplyHead();Warp(landing,lookAt);}
            if(headset && !XRSettings.isDeviceActive){headset=false;Warp(landing,lookAt);}
            if(headset)UpdateXR();else UpdateDesktop();
        }

        void UpdateXR()
        {
            ApplyHead();FitBody();
            hand=InputDevices.GetDeviceAtXRNode(XRNode.RightHand);
            var left=InputDevices.GetDeviceAtXRNode(XRNode.LeftHand);
            if(!IsTracked(hand) && IsTracked(left))hand=left;
            hand.TryGetFeatureValue(XRUse.triggerButton,out bool pressed);
            left.TryGetFeatureValue(XRUse.primaryButton,out bool teleport);
            if(!left.isValid)hand.TryGetFeatureValue(XRUse.primaryButton,out teleport);
            Activate=pressed&&!wasTrigger;ReturnToStation=teleport&&!wasPrimary;
            wasTrigger=pressed;wasPrimary=teleport;
            var right=InputDevices.GetDeviceAtXRNode(XRNode.RightHand);
            right.TryGetFeatureValue(XRUse.secondaryButton,out bool secondary);
            if(secondary&&!wasSecondary){smoothXRTravel=!smoothXRTravel;Acknowledge(smoothXRTravel);}
            wasSecondary=secondary;
            right.TryGetFeatureValue(XRUse.primary2DAxis,out Vector2 turn);
            if(!snapped && Mathf.Abs(turn.x)>.73f)
            {
                transform.RotateAround(view.transform.position,Vector3.up,30*Mathf.Sign(turn.x));snapped=true;
            }
            if(Mathf.Abs(turn.x)<.32f)snapped=false;
            Vector2 movement=Vector2.zero;
            if(smoothXRTravel)left.TryGetFeatureValue(XRUse.primary2DAxis,out movement);
            Move(movement,1.55f);
            Aim=new Ray(view.transform.position,view.transform.forward);
            if(!IsTracked(hand))return;
            bool pointing=hand.TryGetFeatureValue(new InputFeatureUsage<Vector3>("PointerPosition"),out Vector3 pos)
                && hand.TryGetFeatureValue(new InputFeatureUsage<Quaternion>("PointerRotation"),out _);
            Quaternion rotation;
            if(pointing)hand.TryGetFeatureValue(new InputFeatureUsage<Quaternion>("PointerRotation"),out rotation);
            else if(!hand.TryGetFeatureValue(XRUse.devicePosition,out pos)||!hand.TryGetFeatureValue(XRUse.deviceRotation,out rotation))return;
            Aim=new Ray(transform.TransformPoint(pos+Vector3.up*floorOffset),transform.rotation*rotation*Vector3.forward);
        }

        void UpdateDesktop()
        {
            Vector2 move=Vector2.zero,look=Vector2.zero,mousePosition=new Vector2(Screen.width*.5f,Screen.height*.5f);
            bool fast=false,overviewKey=false,clicked=false,centerAim=false;
#if ENABLE_INPUT_SYSTEM
            var k=Keyboard.current;
            if(k!=null)
            {
                move=new Vector2((k.dKey.isPressed?1:0)-(k.aKey.isPressed?1:0),(k.wKey.isPressed?1:0)-(k.sKey.isPressed?1:0));
                fast=k.leftShiftKey.isPressed;ReturnToStation=k.tKey.wasPressedThisFrame;
                overviewKey=k.oKey.wasPressedThisFrame;centerAim=k.eKey.wasPressedThisFrame;
                Shortcut=k.digit1Key.wasPressedThisFrame?0:k.digit2Key.wasPressedThisFrame?1:-1;
            }
            var m=Mouse.current;
            if(m!=null){mousePosition=m.position.ReadValue();clicked=m.leftButton.wasPressedThisFrame;if(m.rightButton.isPressed)look=m.delta.ReadValue()*.14f;}
#elif ENABLE_LEGACY_INPUT_MANAGER
            move=new Vector2((Input.GetKey(KeyCode.D)?1:0)-(Input.GetKey(KeyCode.A)?1:0),(Input.GetKey(KeyCode.W)?1:0)-(Input.GetKey(KeyCode.S)?1:0));
            fast=Input.GetKey(KeyCode.LeftShift);ReturnToStation=Input.GetKeyDown(KeyCode.T);
            overviewKey=Input.GetKeyDown(KeyCode.O);centerAim=Input.GetKeyDown(KeyCode.E);
            Shortcut=Input.GetKeyDown(KeyCode.Alpha1)?0:Input.GetKeyDown(KeyCode.Alpha2)?1:-1;
            mousePosition=Input.mousePosition;clicked=Input.GetMouseButtonDown(0);
            if(Input.GetMouseButton(1))look=new Vector2(Input.GetAxisRaw("Mouse X"),Input.GetAxisRaw("Mouse Y"))*2f;
#endif
            if(overviewKey) {if(aerial)ReturnToStation=true;else Overview();}
            yaw+=look.x;pitch=Mathf.Clamp(pitch-look.y,-85,85);
            transform.rotation=Quaternion.Euler(0,yaw,0);view.transform.localRotation=Quaternion.Euler(pitch,0,0);
            if(aerial)transform.position+=(view.transform.forward*move.y+transform.right*move.x)*(fast?24:9)*Time.deltaTime;
            else Move(move,fast?4:2.2f);
            Activate=clicked||centerAim;Aim=centerAim?new Ray(view.transform.position,view.transform.forward):view.ScreenPointToRay(mousePosition);
        }

        public void Highlight(bool show,Vector3 hit,bool near)
        {
            rayLine.enabled=headset && near && HasTrackedPointer;
            if(rayLine.enabled){rayLine.SetPosition(0,Aim.origin);rayLine.SetPosition(1,hit);}
            aimDot.SetActive(show&&headset);
            if(show)aimDot.transform.position=hit;
        }

        public void Acknowledge(bool success)
        {
            if(headset && hand.isValid && hand.TryGetHapticCapabilities(out var caps) && caps.supportsImpulse)
                hand.SendHapticImpulse(0,success ? .24f : .11f,success ? .10f : .05f);
        }
    }
}
