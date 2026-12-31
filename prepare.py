from server import database,snapshot,save,analyse,cv,np,Path,json,base64
initial=json.loads(Path('public/result.json').read_text())
with database() as db:
    latest=snapshot(db)
    if latest['model']!=initial['model'] or len(latest['slots'])!=len(initial['slots']):
        if latest.get('image'):
            raw=base64.b64decode(latest['image'].split(',')[1])
            data,_=analyse(cv.imdecode(np.frombuffer(raw,np.uint8),1))
            data['image']=latest['image']
            save(db,data)
        else:
            save(db,initial)
