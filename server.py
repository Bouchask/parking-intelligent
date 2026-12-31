import base64,sys,secrets
from django.conf import settings
settings.configure(SECRET_KEY=secrets.token_hex(),ROOT_URLCONF=__name__,ALLOWED_HOSTS=['localhost','127.0.0.1','testserver'])
import django
django.setup()
from django.urls import path
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.core.management import execute_from_command_line
from vision import analyse,cv,np

@require_POST
def scan(request):
    file=request.FILES.get('image')
    if not file or file.size>8000000:
        return JsonResponse({'error':'Image requise, maximum 8 Mo'},status=400)
    try:
        img=cv.imdecode(np.frombuffer(file.read(),np.uint8),1)
        if img is None:raise ValueError('Image illisible')
        data,frame=analyse(img)
        data['image']='data:image/jpeg;base64,'+base64.b64encode(cv.imencode('.jpg',frame)[1]).decode()
        with database() as db:
            save(db,data)
            db.execute("""UPDATE visits SET entered=? WHERE entered IS NULL AND closed IS NULL
                AND slot IN (SELECT id FROM places WHERE state='busy')""",(int(time.time()),))
            return JsonResponse(snapshot(db))
    except ValueError as e:
        return JsonResponse({'error':str(e)},status=400)

import time
import sqlite3,json,os,re,subprocess
from pathlib import Path
from contextlib import contextmanager
from django.views.decorators.http import require_GET
from vision import detect
from markings import read_label, read_plate, read_moroccan

@contextmanager
def database():
    db=sqlite3.connect(os.getenv('PARK_DB','parking.sqlite3'),timeout=10)
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS places(id TEXT PRIMARY KEY,x INTEGER,y INTEGER,state TEXT,distance REAL,service TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS snapshot(id INTEGER PRIMARY KEY,data TEXT)')
            if not db.execute('SELECT 1 FROM snapshot').fetchone():
                save(db,json.loads(Path('public/result.json').read_text()))
            db.row_factory = sqlite3.Row
            db.execute("""CREATE TABLE IF NOT EXISTS visits(
                id INTEGER PRIMARY KEY, slot TEXT NOT NULL, service TEXT NOT NULL,
                plate TEXT NOT NULL, rate INTEGER NOT NULL, booked INTEGER NOT NULL,
                entered INTEGER, exited INTEGER, amount INTEGER, closed TEXT,
                booking_photo BLOB, exit_photo BLOB)""")
            for field in ('slot','plate'):
                db.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS active_{field} ON visits({field}) WHERE closed IS NULL')
            now = int(time.time())
            db.execute("""UPDATE visits SET closed='Expirée'
                WHERE closed IS NULL AND entered IS NULL AND booked<=?""",(now-1200,))
            yield db
    finally:
        db.close()

def save(db,data):
    db.execute('REPLACE INTO snapshot VALUES(1,?)',(json.dumps(data),))
    db.executemany("""INSERT INTO places(id,x,y,state,distance) VALUES(:id,:x,:y,:state,:distance)
    ON CONFLICT(id) DO UPDATE SET x=excluded.x,y=excluded.y,state=excluded.state,distance=excluded.distance""",data['slots'])

def snapshot(db):
    data=json.loads(db.execute('SELECT data FROM snapshot').fetchone()[0])
    data['reserved']=dict(db.execute('SELECT id,service FROM places WHERE service IS NOT NULL'))
    data['visits'] = [dict(r) for r in db.execute("""SELECT id,slot,service,plate,rate,booked,
        entered,exited,amount,closed FROM visits WHERE closed IS NULL OR id IN
        (SELECT id FROM visits WHERE closed IS NOT NULL ORDER BY id DESC LIMIT 100)
        ORDER BY id DESC""")]
    data['now'] = int(time.time())
    for v in data['visits']:
        if not v['closed']:
            data['reserved'][v['slot']] = v['service']
    return data

@require_GET
def status(request):
    with database() as db:
        return JsonResponse(snapshot(db))

services=['Ambulance','Police','Pompiers','Autre service prioritaire','Standard']

def normalize(value):
    value = value.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩ب','0123456789B'))
    return re.sub(r'[\s|.\-/]+', '', value.upper())


def valid(value):
    return bool(re.fullmatch(r'[0-9]{1,5}[^\W\d_][0-9]{1,2}', value))


def error(message, status=400):
    return JsonResponse({'error':message}, status=status)


@require_POST
def assign(request):
    form = request.POST
    action = form.get('action','book')
    plate = normalize(form.get('plate',''))
    if action in ('book','exit'):
        photo = request.FILES.get('image')
        if not photo or not 0 < photo.size <= 8000000:
            return error('Photo de plaque requise (8 Mo maximum)')
        raw = photo.read()
        if cv.imdecode(np.frombuffer(raw,np.uint8),1) is None:
            return error('Photo illisible')
        if not valid(plate):
            return error('Vérifiez le matricule')
    with database() as db:
        now = int(time.time())
        if action == 'book':
            service = form.get('service')
            if service not in services:
                return error('Confirmez le type de véhicule')
            rate = form.get('rate','')
            if not re.fullmatch(r'[0-9]{1,5}([.][0-9]{1,2})?',rate) or float(rate)<=0:
                return error('Tarif horaire invalide')
            if db.execute('SELECT 1 FROM visits WHERE plate=? AND closed IS NULL',(plate,)).fetchone():
                return error('Ce véhicule a déjà une place',409)
            order = 'DESC' if service=='Standard' else 'ASC'
            row = db.execute("""SELECT id FROM places WHERE state='free' AND service IS NULL
                AND id NOT IN (SELECT slot FROM visits WHERE closed IS NULL)
                ORDER BY distance """+order+",id LIMIT 1").fetchone()
            if not row or row[0]!=form.get('slot'):
                return error('Disponibilité modifiée, vérifiez la suggestion',409)
            visit_id = db.execute("""INSERT INTO visits(slot,service,plate,rate,booked,booking_photo)
                VALUES(?,?,?,?,?,?)""",(row[0],service,plate,round(float(rate)*100),now,raw)).lastrowid
        elif action == 'correct':
            matches = corrections(db,plate)
            if len(matches)!=1 or str(matches[0])!=form.get('id'):
                return error('Correction impossible, vérifiez la photo de réservation',409)
            visit_id = matches[0]
            db.execute('UPDATE visits SET plate=? WHERE id=?',(plate,visit_id))
        elif action == 'legacy':
            db.execute('UPDATE places SET service=NULL WHERE id=?',(form.get('slot'),))
            return JsonResponse(snapshot(db))
        else:
            v = db.execute('SELECT id,slot,plate,entered,rate FROM visits WHERE id=? AND closed IS NULL',
                           (form.get('id'),)).fetchone()
            if not v:
                return error('Réservation expirée ou introuvable',409)
            visit_id = v['id']
            if action=='enter' and v['entered'] is None:
                db.execute('UPDATE visits SET entered=? WHERE id=?',(now,visit_id))
            elif action=='cancel' and v['entered'] is None:
                db.execute("UPDATE visits SET closed='Annulée' WHERE id=?",(visit_id,))
            elif action=='exit' and v['entered'] is not None and plate==v['plate']:
                amount = (max(0,now-v['entered'])*v['rate']+1800)//3600
                db.execute("""UPDATE visits SET closed='Terminée',exited=?,amount=?,exit_photo=?
                    WHERE id=?""",(now,amount,raw,visit_id))
                data = json.loads(db.execute('SELECT data FROM snapshot').fetchone()[0])
                for slot in data['slots']:
                    if slot['id']==v['slot']:
                        slot['state']='free'
                save(db,data)
            else:
                return error('Vérifiez le matricule et le statut du véhicule',409)
        return JsonResponse(dict(snapshot(db), changed=visit_id))


def classify(text):
    matches=[name for name,pattern in zip(services,('AMBULANCE|SAMU|SMUR','POLICE|GENDARMERIE','POMPIERS?|FIRE|PROTECTION CIVILE')) if re.search(r'\b('+pattern+r')\b',text.upper())]
    return matches[0] if len(matches)==1 else ''

def display_plate(plate):
    return re.sub(r'^(\d{1,5})([A-Z])(\d{1,2})$',r'\1 \2 \3',plate) if valid(plate) else ''


def plate_from_text(text):
    # Vision can return each compartment of the plate as a separate line.
    lines = [normalize(line) for line in text.splitlines() if normalize(line)]
    candidates = []
    for i, line in enumerate(lines):
        if line == 'MA':
            continue
        for size in (1, 2, 3):
            parts = lines[i:i+size]
            if len(parts)!=size or any(part=='MA' for part in parts):
                continue
            if size>1 and not (parts[0].isdigit() or parts[-1].isdigit()):
                continue
            if any(valid(part) for part in parts) and size>1:
                continue
            candidate = ''.join(parts)
            if valid(candidate):
                candidates.append(candidate)
    return max(candidates,key=len,default='')


def corrections(db, plate):
    if not valid(plate) or db.execute('SELECT 1 FROM visits WHERE closed IS NULL AND plate=?',(plate,)).fetchone():
        return []
    rows = db.execute("""SELECT id,booking_photo FROM visits WHERE closed IS NULL
                         AND plate NOT GLOB '*[^0-9]*' AND booking_photo IS NOT NULL""")
    matches = []
    for visit_id, raw in rows:
        image = cv.imdecode(np.frombuffer(raw,np.uint8),1)
        if image is not None and read_moroccan(image)==plate:
            matches.append(visit_id)
    return matches


@require_POST
def entrance(request):
    file=request.FILES.get('image')
    if not file or file.size>8000000:return JsonResponse({'error':'Photo requise, maximum 8 Mo'},status=400)
    raw=file.read()
    img=cv.imdecode(np.frombuffer(raw,np.uint8),1)
    if img is None:return JsonResponse({'error':'Photo illisible'},status=400)
    plate = read_moroccan(img)
    exiting = request.POST.get('mode')=='exit'
    if exiting and not valid(plate):
        plate = read_plate(img)
    if exiting and valid(plate):
        with database() as db:
            matches = corrections(db,plate)
        return JsonResponse(dict(plate=display_plate(plate), service='', info='Type à confirmer',
                                 correction=matches[0] if len(matches)==1 else None))
    weights,boxes = ('OCR',[]) if exiting else detect(img)
    try:
        text=subprocess.run(['./read-sign'],input=raw,capture_output=True,timeout=2 if exiting else 12,check=True).stdout.decode()
    except (OSError,subprocess.SubprocessError):
        text=''
    if not valid(plate): plate = plate_from_text(text)
    if not plate and not exiting: plate = read_plate(img)
    if exiting: return JsonResponse(dict(plate=display_plate(plate),service=''))
    text+=' '+read_label(img)
    kind=classify(text)
    info='Marquage reconnu' if kind else 'Type indéterminé'
    if not kind and len(boxes)==1 and not any(classify(w) for w in text.split()):
        kind,info='Standard','Aucun marquage prioritaire reconnu, vérifier'
    if len(boxes)>1:kind,info='','Plusieurs véhicules, recadrer la photo'
    plate = display_plate(plate)
    return JsonResponse(dict(plate=plate,service=kind,info=info,count=len(boxes),model=weights))

urlpatterns=[path('api/'+f.__name__,f) for f in (scan,status,assign,entrance)]
if __name__=='__main__':execute_from_command_line(sys.argv)
