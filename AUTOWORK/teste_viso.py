"""AutoWork | Holograma livre com webcam. Python 3.11/3.12.
Simulacao visual: nao aciona nenhum motor fisico.
Dependencias: numpy, opencv-contrib-python, mediapipe (API solutions.hands).
"""
from __future__ import annotations
import argparse
import math
import platform
import time
from dataclasses import dataclass, field
import cv2
import numpy as np

W,H=960,540
MAX_RPM=300.0
BRAKE=1.4
WINDOW='AutoWork | Holograma livre'
CYAN=(255,230,95); AMBER=(65,185,255); VIOLET=(255,135,185)
WHITE=(248,248,245); MINT=(170,255,110); DARK=(18,15,23)

def clamp(v,lo,hi): return max(lo,min(hi,v))
def smooth(a,b,dt,tau=.16): return a+(b-a)*(-math.expm1(-max(dt,0)/tau))
def angle_delta(a,b): return (a-b+math.pi)%math.tau-math.pi

def log(s): print('[AutoWork]',s,flush=True)

@dataclass
class Motor:
    rpm: float=0.
    angle: float=0.
    spread: float=0.
    desired_spread: float=0.
    brake_start: float=0.
    brake_elapsed: float=0.
    braking: bool=False
    def step(self,request,lock,dt):
        old=self.rpm
        locked=lock or self.desired_spread>0 or self.spread>0
        if locked and self.rpm>0:
            if not self.braking:
                self.braking=True; self.brake_start=self.rpm; self.brake_elapsed=0.
            self.brake_elapsed+=dt
            t=min(1.,self.brake_elapsed/BRAKE)
            self.rpm=self.brake_start*(1-t*t*(3-2*t))
            if t==1: self.rpm=0.; self.braking=False
        elif locked:
            self.rpm=0.; self.braking=False
        else:
            self.braking=False
            self.rpm=smooth(self.rpm,clamp(request,0,MAX_RPM),dt,.25)
            if request==0 and self.rpm<.2: self.rpm=0.
        self.angle=(self.angle+(old+self.rpm)*.5*math.tau/60*dt)%math.tau
        if old==0 and self.rpm==0:
            self.spread=smooth(self.spread,self.desired_spread,dt,.22)
            if abs(self.spread-self.desired_spread)<.001: self.spread=self.desired_spread

@dataclass
class Pose:
    # Posicao em coordenadas normalizadas de tela; nao depende da resolucao da webcam.
    center: np.ndarray=field(default_factory=lambda: np.array([.66,.54]))
    target: np.ndarray=field(default_factory=lambda: np.array([.66,.54]))
    zoom: float=1.
    target_zoom: float=1.
    yaw: float=-45.
    target_yaw: float=-45.
    pitch: float=12.
    target_pitch: float=12.
    roll: float=0.
    target_roll: float=0.
    def step(self,dt):
        self.center=smooth(self.center,self.target,dt,.085)
        for k in ('zoom','yaw','pitch','roll'):
            setattr(self,k,smooth(getattr(self,k),getattr(self,'target_'+k),dt,.12))
    def reset(self):
        self.target=np.array([.66,.54]); self.target_zoom=1.; self.target_yaw=-45.; self.target_pitch=12.; self.target_roll=0.

@dataclass
class Hand:
    palm: np.ndarray
    pinch: np.ndarray
    pinched: bool
    open: bool
    fist: bool

class Gestures:
    """Modos exclusivos, confirmacao temporal e ancoragem sem saltos."""
    def __init__(self):
        self.mode='idle'; self.candidate='idle'; self.since=0.; self.anchor=None
    def clear(self):
        self.mode=self.candidate='idle'; self.anchor=None; self.since=0.
    def update(self,hands,pose,motor,now):
        hands=sorted(hands,key=lambda h:h.palm[0]); n=len(hands)
        kind='idle'
        if n==2:
            if all(h.pinched for h in hands): kind='transform'
            elif all(h.open and not h.pinched for h in hands): kind='explode'
        elif n==1:
            h=hands[0]
            if h.pinched: kind='move'
            elif h.fist: kind='orbit'
            elif h.open: kind='rpm'
        if kind=='idle': self.clear(); return 0.,False,'SEM GESTO VALIDO'
        if kind!=self.candidate:
            self.candidate=kind; self.since=now; self.mode='idle'; self.anchor=None
        if now-self.since<.14: return 0.,n==2,'CONFIRMANDO GESTO'
        pts=np.array([h.pinch if kind in ('move','transform') else h.palm for h in hands])
        mid=pts.mean(axis=0)
        d= (pts[1]-pts[0])*[W/H,1] if n==2 else np.zeros(2)
        dist=max(.035,float(np.linalg.norm(d)))
        theta=math.atan2(d[1],d[0])
        if kind!=self.mode:
            self.mode=kind
            self.anchor=(mid.copy(),dist,theta,pose.target.copy(),pose.target_zoom,pose.target_yaw,pose.target_pitch,pose.target_roll,motor.desired_spread)
        p0,d0,t0,c0,z0,y0,pitch0,r0,s0=self.anchor
        delta=mid-p0
        if kind=='move':
            pose.target=np.clip(c0+delta,[.06,.08],[.94,.92]); return 0.,False,'MOVER'
        if kind=='orbit':
            pose.target_yaw=clamp(y0+delta[0]*300,-170,170)
            pose.target_pitch=clamp(pitch0+delta[1]*220,-78,78)
            return 0.,False,'ORBITAR 3D'
        if kind=='transform':
            pose.target=np.clip(c0+delta,[.06,.08],[.94,.92])
            pose.target_zoom=clamp(z0*dist/d0,.45,2.4)
            pose.target_roll=r0-math.degrees(angle_delta(theta,t0))
            return 0.,False,'ZOOM / GIRAR'
        if kind=='explode':
            motor.desired_spread=clamp(s0+(dist-d0)*2.2,0,1)
            return 0.,True,'DESMONTAR / MONTAR'
        return MAX_RPM*clamp((.85-hands[0].palm[1])/.70,0,1),False,'CONTROLAR RPM'

# Cada peca tem geometria, cor e deslocamento axial independentes.
# Ordem do fundo para a frente; unidades relativas, nao dimensoes de engenharia.
PARTS=(
 ('Tampa traseira',-.54,-2.8,1.12,.32,.14,VIOLET),
 ('Rolamento traseiro',-.39,-1.8,.38,.17,.14,AMBER),
 ('Carcaca',0.,-.85,1.19,1.02,.65,CYAN),
 ('Rotor triangular',0.,.15,.93,.18,.34,MINT),
 ('Rolamento frontal',.39,1.1,.38,.17,.14,AMBER),
 ('Tampa frontal',.54,2.0,1.12,.32,.14,VIOLET),
 ('Eixo',0.,3.1,.15,0.,1.45,WHITE),
)
N=36
T=np.arange(N)*math.tau/N

def ring(r,z,n=N,angle=0):
    a=(T if n==N else np.arange(n)*math.tau/n)+angle
    return np.column_stack((r*np.cos(a),r*np.sin(a),np.full(n,z)))

def matrix(p):
    x,y,z=map(math.radians,(p.pitch,p.yaw,p.roll))
    rx=np.array([[1,0,0],[0,math.cos(x),-math.sin(x)],[0,math.sin(x),math.cos(x)]])
    ry=np.array([[math.cos(y),0,math.sin(y)],[0,1,0],[-math.sin(y),0,math.cos(y)]])
    rz=np.array([[math.cos(z),-math.sin(z),0],[math.sin(z),math.cos(z),0],[0,0,1]])
    return rz@rx@ry

def project(points,R,center,scale):
    q=points@R.T
    return np.rint(q[:,:2]*[scale,-scale]+center).astype(np.int32),q[:,2]

def text(img,s,xy,size=.48,col=WHITE,thick=1):
    cv2.putText(img,s,xy,cv2.FONT_HERSHEY_SIMPLEX,size,(12,13,20),thick+3,cv2.LINE_AA)
    cv2.putText(img,s,xy,cv2.FONT_HERSHEY_SIMPLEX,size,col,thick,cv2.LINE_AA)

def panel(img,xy,wh,alpha=.48):
    x,y=xy; w,h=wh; roi=img[y:y+h,x:x+w]
    if roi.size: cv2.addWeighted(roi,1-alpha,np.full_like(roi,DARK),alpha,0,roi)

def render(img,pose,motor):
    h,w=img.shape[:2]; center=pose.center*[w,h]
    scale=min(w/4.5,h/3.1)*pose.zoom/(1+.72*motor.spread)
    R=matrix(pose); shapes=[]; labels=[]
    for i,(name,base,offset,outer,inner,thickness,col) in enumerate(PARTS):
        z=base+offset*motor.spread
        n=3 if i==3 else N
        spin=motor.angle+math.pi/2 if i==3 else motor.angle if i==6 else 0
        a,b=[ring(outer,z+k*thickness/2,n,spin) for k in (-1,1)]
        A,da=project(a,R,center,scale); B,db=project(b,R,center,scale)
        holes=[]
        if inner:
            holes=[project(ring(inner,z+k*thickness/2),R,center,scale)[0] for k in (-1,1)]
        shapes.append((float((da.mean()+db.mean())/2),i,A,B,holes,col))
        labels.append((i,project(np.array([[0,0,z]]),R,center,scale)[0][0],col))
    # Camada unica de pintura translucida reduz o numero de composicoes.
    # Cada anel tem abertura central, preservando a visibilidade da camera.
    overlay=img.copy()
    for _,i,A,B,holes,col in sorted(shapes,key=lambda s:s[0]):
        tone=tuple(int(c*.75) for c in col)
        if i in (3,6):
            cv2.fillConvexPoly(overlay,A,tone,cv2.LINE_AA)
            for j in range(len(A)) if i==3 else range(0,len(A),6):
                k=(j+1)%len(A) if i==3 else (j+6)%len(A)
                cv2.fillConvexPoly(overlay,np.array([A[j],A[k],B[k],B[j]]),tone,cv2.LINE_AA)
            cv2.fillConvexPoly(overlay,B,col,cv2.LINE_AA)
        else:
            # Faixas anulares, sem preencher o centro.
            for outer,hole in ((A,holes[0]),(B,holes[1])):
                for j in range(0,N,3):
                    k=(j+3)%N
                    cv2.fillConvexPoly(overlay,np.array([outer[j],outer[k],hole[k],hole[j]]),tone,cv2.LINE_AA)
    cv2.addWeighted(overlay,.23,img,.77,0,img)
    # Arestas finas de alto contraste, halo discreto apenas no contorno.
    for _,i,A,B,holes,col in sorted(shapes,key=lambda s:s[0]):
        for pts in (A,B,*holes):
            cv2.polylines(img,[pts],True,tuple(int(c*.42) for c in col),3,cv2.LINE_AA)
            cv2.polylines(img,[pts],True,col,1 if i!=3 else 2,cv2.LINE_AA)
        for j in range(3) if i==3 else range(0,N,9):
            cv2.line(img,tuple(A[j]),tuple(B[j]),col,1,cv2.LINE_AA)
        if i==3:
            mark=project(np.array([[.55*math.cos(motor.angle+math.pi/2),.55*math.sin(motor.angle+math.pi/2),.18+.15*motor.spread]]),R,center,scale)[0][0]
            cv2.circle(img,tuple(mark),4,WHITE,-1,cv2.LINE_AA)
    # Numero acompanha cada componente; legenda textual permanece fixa.
    if motor.spread>.30:
        for i,p,col in labels:
            if 12<p[0]<w-12 and 12<p[1]<h-12:
                cv2.circle(img,tuple(p),10,DARK,-1,cv2.LINE_AA)
                cv2.circle(img,tuple(p),10,col,1,cv2.LINE_AA)
                text(img,str(i+1),tuple(p+[-4,4]),.38,col)
    return img

class Tracking:
    def __init__(self): self.tracker=None; self.error=''; self.previous={}
    def start(self):
        self.close()
        try:
            import mediapipe as mp
            self.tracker=mp.solutions.hands.Hands(max_num_hands=2,model_complexity=0,min_detection_confidence=.5,min_tracking_confidence=.5)
            self.error=''; log('Reconhecimento gestual ativo')
        except Exception as exc:
            self.error=str(exc); log('Gestos indisponiveis: '+self.error)
    def read(self,frame):
        if self.tracker is None: return []
        try:
            # Inferencia em resolucao reduzida, mantendo a proporcao original.
            h,w=frame.shape[:2]
            small=cv2.resize(frame,(min(w,640),max(1,round(h*min(w,640)/w))))
            res=self.tracker.process(cv2.cvtColor(small,cv2.COLOR_BGR2RGB))
            hands=[]; current={}
            for i,hand in enumerate(res.multi_hand_landmarks or []):
                pts=np.array([(p.x,p.y) for p in hand.landmark]); metric=pts*[w/h,1]
                palm=pts[[0,5,9,13,17]].mean(axis=0)
                width=max(.015,np.linalg.norm(metric[5]-metric[17]))
                ratio=np.linalg.norm(metric[4]-metric[8])/width
                # Histerese para evitar alternancia de modos ao fechar os dedos.
                side=res.multi_handedness[i].classification[0].label if res.multi_handedness and i<len(res.multi_handedness) else str(i)
                pinched=ratio<(.48 if self.previous.get(side,False) else .32)
                current[side]=pinched
                ext=sum(np.linalg.norm(metric[t]-metric[0])>1.15*np.linalg.norm(metric[t-2]-metric[0]) for t in (8,12,16,20))
                hands.append(Hand(palm,(pts[4]+pts[8])/2,pinched,ext>=3,ext==0 and not pinched))
            self.previous=current
            return hands
        except Exception as exc:
            self.error=str(exc); log('Falha de reconhecimento: '+self.error); self.close(); return []
    def close(self):
        if self.tracker is not None:
            try: self.tracker.close()
            except Exception: pass
        self.tracker=None; self.previous={}

def open_camera(index,backend):
    apis={'dshow':cv2.CAP_DSHOW,'msmf':cv2.CAP_MSMF,'any':cv2.CAP_ANY}
    names=([backend] if backend!='auto' else ['dshow','msmf','any'] if platform.system()=='Windows' else ['any'])
    for i in ([index] if index>=0 else range(3)):
        for name in names:
            log(f'Camera {i} / {name}')
            cap=None; keep=False
            try:
                cap=cv2.VideoCapture(i,apis[name])
                if not cap.isOpened(): continue
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,960); cap.set(cv2.CAP_PROP_FRAME_HEIGHT,540)
                for _ in range(8):
                    ok,raw=cap.read()
                    if ok and raw is not None and raw.size:
                        keep=True; log('Camera conectada'); return cap,raw
                    time.sleep(.04)
            except Exception as exc: log(str(exc))
            finally:
                if cap is not None and not keep: cap.release()
    log('Sem camera. Confira permissoes do Windows e feche outros apps.'); return None,None

def fit_camera(raw):
    # Mantem o campo de visao integral sem esticar nem cortar as maos.
    h,w=raw.shape[:2]
    scale=min(W/w,H/h)
    nw,nh=max(1,round(w*scale)),max(1,round(h*scale))
    frame=np.full((H,W,3),DARK,np.uint8)
    x,y=(W-nw)//2,(H-nh)//2
    frame[y:y+nh,x:x+nw]=cv2.resize(cv2.flip(raw,1),(nw,nh),interpolation=cv2.INTER_LINEAR)
    return frame

def hud(img,motor,status,warning,manual,help_on):
    panel(img,(16,14),(245,83),.55)
    text(img,'AUTOWORK / ROTOR',(28,34),.44,CYAN)
    text(img,f'{motor.rpm:05.1f} RPM',(28,61),.83,WHITE,2)
    state='FREANDO' if motor.braking else f'DESMONTAGEM {motor.spread*100:.0f}%' if motor.spread>0 or motor.desired_spread>0 else 'MONTADO'
    text(img,state,(28,83),.43,AMBER if motor.braking else MINT)
    if motor.spread>.20:
        panel(img,(16,110),(215,178),.46)
        for i,(name,*_,col) in enumerate(PARTS): text(img,f'{i+1}  {name}',(27,133+i*23),.43,col)
    if warning:
        panel(img,(16,H-60),(W-32,44),.63); text(img,warning,(28,H-33),.49,AMBER)
    else: text(img,('TECLADO / ' if manual else '')+status,(22,H-22),.48,CYAN)
    if help_on:
        panel(img,(W-314,14),(298,144),.53)
        for i,s in enumerate(['Pinça: mover | Punho: orbitar','Duas pinças: zoom e giro','Duas maos abertas: separar','Uma mao aberta: RPM','M: teclado | G: gestos | C: camera','H: ajuda | F: tela cheia | Q: sair']):
            text(img,s.replace('ç','c'),(W-303,34+i*22),.40,WHITE)

def run(args):
    pose=Pose(); motor=Motor(); control=Gestures(); track=Tracking()
    cap=None; raw=None; manual=args.demo; manual_rpm=0.; help_on=False; full=args.fullscreen
    cv2.namedWindow(WINDOW,cv2.WINDOW_NORMAL); cv2.resizeWindow(WINDOW,W,H)
    if full: cv2.setWindowProperty(WINDOW,cv2.WND_PROP_FULLSCREEN,cv2.WINDOW_FULLSCREEN)
    try:
        if not args.demo:
            cap,raw=open_camera(args.camera,args.backend); track.start()
        last=time.perf_counter(); last_hand=last
        while True:
            now=time.perf_counter(); dt=min(.10,max(0.,now-last)); last=now
            hands=[]; warning=''; status=''
            if cap is not None:
                ok,raw=cap.read()
                if not ok or raw is None or not raw.size:
                    cap.release(); cap=None; log('Captura interrompida. Pressione C.')
            if cap is not None:
                frame=fit_camera(raw); hands=track.read(frame) if not manual else []
            else: frame=np.full((H,W,3),DARK,np.uint8)
            if manual:
                request=manual_rpm; lock=False; status='W/S RPM | E/R montagem | setas mover'
            else:
                request,lock,status=control.update(hands,pose,motor,now)
                if hands: last_hand=now
            if cap is None and not args.demo: warning='CAMERA INDISPONIVEL | C: reconectar | M: teclado'
            elif not manual and track.tracker is None: warning='GESTOS INDISPONIVEIS | G: reiniciar | M: teclado'
            elif not manual and not hands and now-last_hand>.45: warning='MAOS NAO DETECTADAS | ilumine e enquadre as maos'
            motor.step(request,lock,dt); pose.step(dt); render(frame,pose,motor)
            for hand in hands:
                p=hand.pinch if hand.pinched else hand.palm
                cv2.circle(frame,tuple(np.rint(p*[W,H]).astype(int)),6,CYAN if hand.pinched else MINT,1,cv2.LINE_AA)
            hud(frame,motor,status,warning,manual,help_on)
            cv2.imshow(WINDOW,frame); key=cv2.waitKeyEx(1)
            if key in (27,ord('q'),ord('Q')): break
            if key>=0:
                k=chr(key&255).lower() if key<256 else ''
                if k=='h': help_on=not help_on
                elif k=='f':
                    full=not full; cv2.setWindowProperty(WINDOW,cv2.WND_PROP_FULLSCREEN,cv2.WINDOW_FULLSCREEN if full else cv2.WINDOW_NORMAL)
                elif k=='c':
                    if cap is not None: cap.release()
                    cap,raw=open_camera(args.camera,args.backend); track.start(); control.clear(); last=time.perf_counter()
                elif k=='g': manual=False; manual_rpm=0.; track.start(); control.clear()
                elif k=='m': manual=True; manual_rpm=0.; control.clear()
                elif k=='0': pose.reset(); control.clear()
                elif (k and k in 'wser+-ad=') or key in (2424832,2490368,2555904,2621440,65361,65362,65363,65364):
                    manual=True; control.clear()
                    if k=='w': manual_rpm=clamp(manual_rpm+30,0,MAX_RPM)
                    elif k=='s': manual_rpm=clamp(manual_rpm-30,0,MAX_RPM)
                    elif k=='e': motor.desired_spread=1.
                    elif k=='r': motor.desired_spread=0.
                    elif k in ('+','='): pose.target_zoom=clamp(pose.target_zoom+.12,.45,2.4)
                    elif k=='-': pose.target_zoom=clamp(pose.target_zoom-.12,.45,2.4)
                    elif k=='a': pose.target_yaw-=5
                    elif k=='d': pose.target_yaw+=5
                    else:
                        shift={2424832:(-.03,0),65361:(-.03,0),2490368:(0,-.03),65362:(0,-.03),2555904:(.03,0),65363:(.03,0),2621440:(0,.03),65364:(0,.03)}.get(key,(0,0))
                        pose.target=np.clip(pose.target+shift,[.06,.08],[.94,.92])
            if cv2.getWindowProperty(WINDOW,cv2.WND_PROP_VISIBLE)<1: break
    finally:
        track.close()
        if cap is not None: cap.release()
        cv2.destroyAllWindows()

def self_test(preview=None):
    m=Motor(rpm=300); p=Pose(); g=Gestures()
    m.desired_spread=1
    for _ in range(83):
        m.step(300,False,1/60); assert m.spread==0
    for _ in range(180):
        m.step(300,False,1/60); assert m.rpm==0
    assert m.spread==1
    a=m.angle
    m.step(300,False,.1); assert m.angle==a
    m.desired_spread=0
    for _ in range(240): m.step(300,False,1/60)
    assert m.spread==0 and m.rpm>290
    def hand(x,y,pinch=False,opened=True,fist=False):
        pt=np.array([x,y]); return Hand(pt,pt,pinch,opened,fist)
    m=Motor(); c=p.target.copy()
    g.update([hand(.4,.4,True)],p,m,0); g.update([hand(.4,.4,True)],p,m,.2)
    g.update([hand(.5,.5,True)],p,m,.3); assert np.allclose(p.target,c+.1)
    g.clear(); g.update([hand(.3,.4,True),hand(.5,.4,True)],p,m,1); g.update([hand(.3,.4,True),hand(.5,.4,True)],p,m,1.2)
    g.update([hand(.2,.4,True),hand(.6,.4,True)],p,m,1.3); assert abs(p.target_zoom-2)<1e-8
    g.clear(); g.update([hand(.3,.5),hand(.5,.5)],p,m,2); g.update([hand(.3,.5),hand(.5,.5)],p,m,2.2)
    g.update([hand(.1,.5),hand(.8,.5)],p,m,2.3); assert m.desired_spread==1
    g.update([],p,m,2.4); assert m.desired_spread==1
    g.clear(); g.update([hand(.4,.4,opened=False,fist=True)],p,m,3); g.update([hand(.4,.4,opened=False,fist=True)],p,m,3.2)
    yaw=p.target_yaw
    g.update([hand(.5,.45,opened=False,fist=True)],p,m,3.3); assert p.target_yaw>yaw
    g.clear(); g.update([hand(.3,.4,True),hand(.6,.4,True)],p,m,4); g.update([hand(.3,.4,True),hand(.6,.4,True)],p,m,4.2)
    roll=p.target_roll
    g.update([hand(.3,.3,True),hand(.6,.5,True)],p,m,4.3); assert abs(p.target_roll-roll)>10
    assert fit_camera(np.zeros((480,640,3),np.uint8)).shape==(H,W,3)
    p=Pose(); m.spread=1; p.center=np.array([.60,.54]); img=np.full((H,W,3),(44,39,47),np.uint8)
    before=img.copy(); render(img,p,m); assert np.count_nonzero(img!=before)>1000
    hud(img,m,'DESMONTAR','',False,False)
    if preview: assert cv2.imwrite(preview,img)
    print('OK: frenagem, intertravamento, remontagem, deslocamento, zoom, orbita, giro, gestos simulados e renderizacao.',flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--camera',type=int,default=-1)
    ap.add_argument('--backend',choices=['auto','dshow','msmf','any'],default='auto')
    ap.add_argument('--fullscreen',action='store_true'); ap.add_argument('--demo',action='store_true')
    ap.add_argument('--self-test',action='store_true'); ap.add_argument('--preview')
    args=ap.parse_args()
    if args.self_test or args.preview: self_test(args.preview)
    else: run(args)
