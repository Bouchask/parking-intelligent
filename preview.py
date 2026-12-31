from pathlib import Path
Path('index.html').write_text("""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Parking · Aperçu local</title><link rel="stylesheet" href="app/style.css">
<main><header><strong><i>P</i> Parc / Aperçu hors ligne</strong>Image de test</header>
<h1>État du parking</h1><div class="grid"><article><img style="width:100%" src="public/analysis.jpg" alt="Parking annoté"><p id="counts"></p></article>
<article>Véhicule<select><option>Ambulance</option><option>Police</option><option>Pompiers</option><option>Autre service prioritaire</option><option>Standard</option></select><div class="pick">Suggestion<b></b></div><p>Distance directe en pixels. Sortie supposée en bas de l’allée centrale.</p></article></div>
<p id="model"></p><p>Pour analyser une autre image, lancer ./start.sh dans le dossier du projet.</p></main>
<script>const data="""+Path('public/result.json').read_text()+"""
const free=data.slots.filter(s=>s.state==='free').sort((a,b)=>a.distance-b.distance)
document.querySelector('#counts').textContent=free.length+' libres (vert) · '+data.slots.filter(s=>s.state==='busy').length+' occupées (rouge) · '+data.slots.filter(s=>s.state==='check').length+' à vérifier (jaune)'
document.querySelector('#model').textContent=data.model+' · SIFT + RANSAC · HOG + luminosité'+(data.slots.some(s=>s.coverage)?'':' · Aucune détection YOLO sur les places')
const select=document.querySelector('select')
select.onchange=()=>document.querySelector('b').textContent=free.at(select.value==='Standard'?-1:0)?.id||'Aucune'
select.onchange()
</script></html>""")
