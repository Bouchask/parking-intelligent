import os,tempfile
tmp=tempfile.TemporaryDirectory()
os.environ["PARK_DB"]=tmp.name+"/test.db"
import server
from django.test import Client
from vision import cv,ref,align
import numpy as np
client=Client()
with open('public/reference.jpg','rb') as f:
    response=client.post('/api/scan',{'image':f})
assert response.status_code==200
slots=response.json()['slots']
free=sorted((s for s in slots if s['state']=='free'),key=lambda s:s['distance'])
print(len(slots),[s['id'] for s in free])
assert len(slots)==71 and len(free)==12 and free[0]['id']=='C11'
assert len({s['id'] for s in slots})==71
assert [sum(s['line']==n for s in slots) for n in range(1,7)]==[12]*5+[11]
assert any(s['id']=='F11' and s['line']==6 for s in free)
shift=cv.warpAffine(ref,np.float32([[1,0,6],[0,1,-4]]),(750,450))
fixed,n=align(shift)
assert cv.absdiff(fixed,ref)[12:-12,12:-12].mean()<3
assert client.post('/api/scan').status_code==400
print('OK')
from unittest.mock import patch

def act(action, **values):
    if action in ('book','exit') and 'image' not in values:
        with open('public/reference.jpg','rb') as photo:
            return client.post('/api/assign',dict(action=action,image=photo,**values))
    return client.post('/api/assign',dict(action=action,**values))

booking=dict(service='Ambulance',slot='C11',plate='123-A-45',rate='5')
with patch('server.time.time',return_value=1800000000) as clock:
    assert act('book',image='',**booking).status_code==400
    first=act('book',**booking).json()
    assert first['reserved']=={'C11':'Ambulance'}
    assert act('book',**booking).status_code==409
    clock.return_value+=1200
    assert act('enter',id=first['changed']).status_code==409
    second=act('book',**booking).json()
    visit=second['changed']
    clock.return_value+=60
    assert act('enter',id=visit).status_code==200
    clock.return_value+=5400
    assert act('exit',id=visit,plate='123B45').status_code==409
    result=act('exit',id=visit,plate='123 A 45').json()
    assert not result['reserved']
    stay,expired=result['visits']
    assert expired['closed']=='Expirée'
    assert stay['amount']==750 and stay['exited']-stay['entered']==5400
    assert act('exit',id=visit,plate='123A45').status_code==409
print('Réservations OK')
assert server.classify('POLICE')=='Police'
from django.core.files.uploadedfile import SimpleUploadedFile
for word,expected in [('POLICE','Police'),('AMBULANCE','Ambulance'),('POMPIERS','Pompiers')]:
    image=np.full((200,700,3),255,np.uint8)
    cv.putText(image,word,(20,130),0,3,(0,0,0),6)
    file=SimpleUploadedFile('test.jpg',cv.imencode('.jpg',image)[1].tobytes())
    response=client.post('/api/entrance',{'image':file}).json()
    print(response)
    assert response['service']==expected

from markings import read_plate
image=np.full((180,650,3),255,np.uint8)
cv.putText(image,'12345 A 67',(14,130),0,3,(0,0,0),6)
assert read_plate(image)=='12345A67'
file=SimpleUploadedFile('plate.jpg',cv.imencode('.jpg',image)[1].tobytes())
assert client.post('/api/entrance',{'image':file}).json()['plate']=='12345 A 67'
print('Plaque OK')

# A new aerial observation confirms occupancy only for a live reservation.
observed=client.get('/api/status').json()
next(s for s in observed['slots'] if s['id']=='C11')['state']='busy'
third=act('book',**booking).json()['changed']
with patch('server.analyse',return_value=({'slots':observed['slots']},ref)):
    with open('public/reference.jpg','rb') as f:
        updated=client.post('/api/scan',{'image':f}).json()
assert updated['visits'][0]['entered']
assert act('exit',id=third,plate='123A45').status_code==200
fourth=act('book',**booking).json()['changed']
assert act('cancel',id=fourth).json()['visits'][0]['closed']=='Annulée'
print('Occupation et annulation OK')

assert server.normalize('١٢٣٤٥ | ب | ٠٠') == '12345B00'
# Exercise the bilingual panel without storing a personal photo in the project.
image=np.full((180,700,3),255,np.uint8)
for word,pos,scale in [('MA',(8,100),1),('12345',(85,130),3),('B',(430,130),1.5),('00',(523,130),3)]:
    cv.putText(image,word,pos,0,scale,(0,0,0),round(2*scale))
cv.ellipse(image,(446,56),(17,9),0,0,180,(0,0,0),5)
cv.line(image,(413,82),(479,82),(0,0,0),2)
assert server.read_moroccan(image)=='12345B00'

raw=cv.imencode('.png',image)[1].tobytes()
assert act('book',**dict(booking,plate='500')).status_code==400
with server.database() as db:
    legacy=db.execute("""INSERT INTO visits(slot,plate,service,rate,booked,entered,booking_photo)
        VALUES('D07','500','Standard',500,100,120,?)""",(raw,)).lastrowid
with patch('server.detect',side_effect=AssertionError('YOLO inutile à la sortie')):
    result=client.post('/api/entrance',dict(mode='exit',image=SimpleUploadedFile('ma.png',raw))).json()
assert result['correction']==legacy and result['plate']=='12345 B 00'
assert act('correct',id=legacy,plate='12345B01').status_code==409
assert act('correct',id=legacy,plate=result['plate']).status_code==200
assert act('exit',id=legacy,plate=result['plate'],image=SimpleUploadedFile('ma.png',raw)).status_code==200
print('Correction et sortie OK')

for blocks in ('MA\n12345\nB\n00','12345 B\n00','12345\nB 00','12345 | ب | 00'):
    assert server.display_plate(server.plate_from_text(blocks))=='12345 B 00'
assert not server.plate_from_text('12345')
with patch('server.read_moroccan',return_value=''), patch('server.read_plate',return_value='12345'), \
     patch('server.subprocess.run') as vision_reader, patch('server.detect',return_value=('test',[])):
    vision_reader.return_value.stdout=b'MA\n12345\nB\n00'
    for mode in ('book','exit'):
        photo=SimpleUploadedFile('ma.png',raw)
        assert client.post('/api/entrance',dict(mode=mode,image=photo)).json()['plate']=='12345 B 00'
print('Matricule complet OK')
