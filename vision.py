import os
from pathlib import Path
from functools import lru_cache
import cv2 as cv
import numpy as np

os.environ.setdefault('YOLO_CONFIG_DIR',str(Path('.config').resolve()))
os.environ.setdefault('MPLCONFIGDIR',str(Path('.config').resolve()))
os.environ['YOLO_OFFLINE']='true'
from ultralytics import YOLO

def resize(img):
    return cv.resize(img,(750,450),interpolation=cv.INTER_AREA)

ref=resize(cv.imread('public/reference.jpg'))
hog=cv.HOGDescriptor((64,24),(16,16),(8,8),(8,8),9)
# Left and right boundaries and centre lines measured on the reference.
rows=[(269,344,[71,101,134,162,193,222,252,281,312,342,371,401]),
      (344,419,[71,101,134,162,193,222,252,281,312,342,371,401]),
      (506,581,[65,95,126,158,188,219,249,280,311,342,372,402]),
      (31,106,[71,102,136,165,194,222,253,284,316,345,375,407]),
      (106,181,[71,102,136,165,194,222,253,284,316,345,375,407]),
      (605,680,[103,130,160,190,219,250,281,311,342,372,402])]
exit_point=(462,448)

def align(img):
    sift=cv.SIFT_create()
    a,x=sift.detectAndCompute(resize(img),None)
    b,y=sift.detectAndCompute(ref,None)
    pairs=[] if x is None else [m for m,n in cv.BFMatcher().knnMatch(x,y,k=2) if m.distance<.72*n.distance]
    if len(pairs)>=20:
        src,dst=[np.float32(p) for p in zip(*[(a[m.queryIdx].pt,b[m.trainIdx].pt) for m in pairs])]
        H,mask=cv.findHomography(src,dst,cv.RANSAC,3)
        if H is not None and mask.sum()>=18 and mask.mean()>.45:
            return cv.warpPerspective(resize(img),H,(750,450)),int(mask.sum())
    raise ValueError('Vue incompatible avec le parking de référence')

@lru_cache(maxsize=1)
def model(weights):
    return YOLO(weights)

def detect(frame):
    weights='yolo11s-obb.pt' if Path('yolo11s-obb.pt').exists() else 'yolov8n.pt'
    result=model(weights).predict(frame,conf=.18,imgsz=1280,verbose=False)[0]
    boxes=result.obb if result.obb is not None else result.boxes
    polygons=[]
    for box in boxes:
        if result.names[int(box.cls.item())] not in ('small-vehicle','large-vehicle','car','truck','bus','motorcycle'):continue
        if result.obb is not None:
            poly=box.xyxyxyxy[0].cpu().numpy()
        else:
            l,t,r,b=box.xyxy[0].tolist()
            poly=[[l,t],[r,t],[r,b],[l,b]]
        polygons.append(np.float32(poly))
    return weights,polygons

def analyse(img):
    frame,n=align(img)
    weights,polys=detect(frame)
    slots=[]
    for col,(l,r,ys) in enumerate(rows):
        for i,y in enumerate(ys):
            rect=np.float32([[l,y-14],[r,y-14],[r,y+14],[l,y+14]])
            overlap=max([cv.intersectConvexConvex(rect,p)[0]/cv.contourArea(rect) for p in polys] or [0])
            crop=cv.cvtColor(frame[y-11:y+11,l+5:r-5],cv.COLOR_BGR2GRAY)
            h=hog.compute(cv.resize(crop,(64,24))).reshape(-1,9)
            energy=float(np.mean(h.max(axis=1))*crop.std())
            state='busy' if overlap>.19 or energy>6 or crop.mean()>195 else 'check' if energy>5.5 or overlap>.07 else 'free'
            if np.any(crop==0) and np.mean(crop==0)>.12: state="check"
            distance=np.hypot((l+r)/2-exit_point[0],y-exit_point[1])
            # Keep the original ten F identifiers attached to their physical bays.
            number=(i or 11) if col==5 else i+1
            slots.append(dict(id=f'{chr(65+col)}{number:02}',line=[3,4,5,1,2,6][col],x=l,y=y-14,state=state,hog=round(energy,2),coverage=round(overlap,2),distance=round(float(distance),1)))
    return dict(model=weights,inliers=n,slots=slots,exit=exit_point),frame

if __name__=='__main__':
    import json
    data,frame=analyse(ref)
    Path('public/result.json').write_text(json.dumps(data))
    for line,(left,_,_) in enumerate(sorted(rows),1):
        cv.rectangle(frame,(left,20),(left+72,41),(41,45,15),-1)
        cv.putText(frame,f'Ligne {line}',(left+5,35),0,.47,(255,255,255),1,cv.LINE_AA)
    for s in data['slots']:
        print(*[s[k] for k in ('id','state','hog','coverage')])
        x,y=s['x'],s['y']
        color={'free':(90,230,30),'busy':(50,60,240),'check':(0,190,255)}[s['state']]
        cv.rectangle(frame,(x,y),(x+74,y+28),color,2)
        cv.putText(frame,s['id'],(x+3,y+19),0,.45,color,1,cv.LINE_AA)
    cv.imwrite('public/analysis.jpg',frame)
