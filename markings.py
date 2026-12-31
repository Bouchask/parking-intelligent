import cv2 as cv
import numpy as np
from functools import lru_cache

@lru_cache(None)
def templates():
    result=[]
    for word in ('POLICE','AMBULANCE','POMPIERS','SAMU','GENDARMERIE'):
        for font in [0,2]:
            for width in [2,4]:
                image=np.zeros((90,700),np.uint8)
                cv.putText(image,word,(5,65),font,2,255,width)
                x,y,w,h=cv.boundingRect(image)
                result.append((word,w/h,cv.resize(image[y:y+h,x:x+w],(192,36))))
    return result

def read_label(image):
    factor=min(1,1200/max(image.shape[:2]))
    gray=cv.cvtColor(cv.resize(image,None,fx=factor,fy=factor),cv.COLOR_BGR2GRAY)
    mask=cv.threshold(gray,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[1]
    found=set()
    for ink in [mask,255-mask]:
        for size in [7,17,35]:
            lines=cv.morphologyEx(ink,cv.MORPH_CLOSE,np.ones((3,size),np.uint8))
            for contour in cv.findContours(lines,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
                x,y,w,h=cv.boundingRect(contour)
                if h<12 or not 2<w/h<14:continue
                patch=cv.resize(ink[y:y+h,x:x+w],(192,36))
                for word,ratio,template in templates():
                    if abs(w/h/ratio-1)<.28 and cv.matchTemplate(patch,template,cv.TM_CCOEFF_NORMED)[0,0]>.69:
                        found.add(word)
    return ' '.join(found)


@lru_cache(None)
def glyphs():
    samples = []
    for char in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ':
        for font in (0, 2):
            for thickness in (3, 6, 9):
                canvas = np.zeros((110, 130), np.uint8)
                cv.putText(canvas, char, (10, 85), font, 3, 255, thickness)
                x, y, w, h = cv.boundingRect(canvas)
                samples.append((char, w/h, cv.resize(canvas[y:y+h, x:x+w], (28, 40))))
    return samples


def read_plate(image):
    """Fallback for a tightly cropped, horizontal single line on a light plate."""
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    mask = cv.threshold(gray, 0, 255, cv.THRESH_BINARY_INV | cv.THRESH_OTSU)[1]
    boxes = cv.connectedComponentsWithStats(mask)[2][1:]
    row = sorted((x,y,w,h) for x,y,w,h,area in boxes
                 if max(14, gray.shape[0]*.22) <= h < gray.shape[0]*.96
                 and .12 < w/h < 1.3 and area > .12*w*h)
    if not 3 <= len(row) <= 16:
        return ''
    height = np.median([h for x,y,w,h in row])
    center = np.median([y+h/2 for x,y,w,h in row])
    result = ''
    for x,y,w,h in row:
        if abs(h-height) > height*.25 or abs(y+h/2-center) > height*.2:
            return ''
        patch = cv.resize(mask[y:y+h,x:x+w], (28,40))
        score, char = max((cv.matchTemplate(patch, sample, cv.TM_CCOEFF_NORMED)[0,0]
                           - .25*abs(w/h-ratio), char)
                          for char, ratio, sample in glyphs())
        if score < .54:
            return ''
        result += char
    return result if sum(c.isdigit() for c in result)>=2 else ''


@lru_cache(None)
def plate_fonts():
    from PIL import Image, ImageDraw, ImageFont
    samples = [(char, patch) for char, _, patch in glyphs()]
    for face in ('DIN Condensed Bold', 'DIN Alternate Bold', 'Arial Narrow Bold'):
        try:
            font = ImageFont.truetype('/System/Library/Fonts/Supplemental/'+face+'.ttf', 96)
        except OSError:
            continue
        for char in '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            canvas = Image.new('L', (160, 160))
            ImageDraw.Draw(canvas).text((8, 8), char, font=font, fill=255)
            samples.append((char, np.asarray(canvas.crop(canvas.getbbox()).resize((28,40)))))
    return samples


def plate_character(mask, box, digit):
    x,y,w,h = box
    patch = cv.resize(mask[y:y+h,x:x+w], (28,40))
    # Closed counters distinguish similar narrow digits such as 3 and 8.
    holes = sum(cv.contourArea(c)>20 for c in cv.findContours(
        patch, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0])-1
    allowed = {0:'123457',1:'0469',2:'8'}.get(holes,'0123456789')
    return max((float(cv.matchTemplate(patch, template, cv.TM_CCOEFF_NORMED)[0,0]),char)
               for char,template in plate_fonts()
               if (char in allowed if digit else char.isalpha()))


def read_moroccan(image):
    """Locate two tall number groups separated by a bilingual letter panel."""
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    if gray.shape[1]>1400:
        gray = cv.resize(gray,(1400,round(gray.shape[0]*1400/gray.shape[1])))
    mask = cv.threshold(gray,0,255,cv.THRESH_BINARY_INV | cv.THRESH_OTSU)[1]
    components = cv.connectedComponentsWithStats(mask)[2][1:]
    boxes = sorted((int(x),int(y),int(w),int(h)) for x,y,w,h,a in components
                   if h>=max(12,gray.shape[0]*.045) and .1<w/h<1 and a>.12*w*h)
    if len(boxes)>120:
        return ''
    choices = []
    for letter in boxes:
        x,y,w,h = letter
        center = x+w/2
        # The Latin letter sits in the lower half, below the Arabic letter.
        digits = [b for b in boxes if 1.5*h<b[3]<2.9*h and
                  abs(b[1]+b[3]-y-h)<.85*h and b[2]<.8*b[3]]
        left = [b for b in digits if center-10*h<b[0]<center-h]
        right = [b for b in digits if center+h<b[0]<center+6*h]
        if not (1<=len(left)<=5 and 1<=len(right)<=2):
            continue
        if center-left[-1][0]-left[-1][2]>4*h or right[0][0]-center>4*h:
            continue
        if any(b[0]-a[0]-a[2]>h for group in (left,right) for a,b in zip(group,group[1:])):
            continue
        if not any(abs(a+b/2-center)<.6*h and y-2*h<t<y-.45*h
                   for a,t,b,d,area in components if .25*h<d<1.3*h and b<2*h):
            continue
        readings = [plate_character(mask,b,b!=letter) for b in left+[letter]+right]
        scores,chars = zip(*readings)
        if min(scores)>.48 and np.mean(scores)>.64:
            choices.append((np.mean(scores),''.join(chars)))
    return max(choices,default=(0,''))[1]
