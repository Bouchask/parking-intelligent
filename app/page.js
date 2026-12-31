'use client'
import {useState,useEffect,useRef} from 'react'
import initial from '../public/result.json'

const date=t=>t?new Date(t*1000).toLocaleString('fr-FR'):'—'
const money=c=>(c/100).toFixed(2)+' DH'
const keyOf=s=>s.toUpperCase().replace(/ب/g,'B').replace(/[٠-٩]/g,c=>String(c.charCodeAt(0)-1632)).replace(/[\s|.\/-]+/g,'')
const formatted=s=>keyOf(s).replace(/^(\d{1,5})([^0-9])(\d{1,2})$/u,'$1 $2 $3')
const duration=t=>[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(n=>String(n).padStart(2,'0')).join(':')

export default function Dashboard(){
 const [data,set]=useState(initial),[service,select]=useState('Standard')
 const [message,report]=useState(''),[pending,wait]=useState(false)
 const [mode,modeTo]=useState('book'),[photo,upload]=useState(null)
 const [plate,type]=useState(''),[rate,price]=useState('5'),[hint,describe]=useState('')
 const [reading,read]=useState(null)
 const [ticket,show]=useState(null),[now,tick]=useState(0)
 const version=useRef(0)
 useEffect(()=>{
   if(pending)return
   let live=true
   async function refresh(){
     const seq=++version.current
     try{
       const res=await fetch('/api/status',{cache:'no-store'})
       if(!res.ok)throw Error()
       const next=await res.json()
       if(live&&seq===version.current){set(next);tick(next.now)}
     }catch{if(live)report('Base indisponible · relancez ./start.sh')}
   }
   refresh()
   const timer=setInterval(refresh,5000)
   return ()=>{live=false;clearInterval(timer)}
 },[pending])
 useEffect(()=>{
   const timer=setInterval(()=>tick(t=>t+1),1000)
   return ()=>clearInterval(timer)
 },[])
 const visits=data.visits||[]
 const active=visits.filter(v=>!v.closed)
 const occupied=new Set(active.filter(v=>v.entered).map(v=>v.slot))
 const complete=/^[0-9]{1,5}\p{L}[0-9]{1,2}$/u.test(keyOf(plate))
 const correction=active.find(v=>v.id===reading?.correction && keyOf(plate)===keyOf(reading.plate))
 const match=active.find(v=>v.plate===keyOf(plate))
 const reserved=data.reserved||{}
 const total=data.slots.length
 const free=data.slots.filter(s=>s.state==='free'&&!reserved[s.id]).sort((a,b)=>a.distance-b.distance)
 const lines=[...'DEABCF'].map((letter,index)=>{
   const slots=data.slots.filter(s=>s.id.startsWith(letter))
   return {number:index+1,letter,x:slots[0].x,total:slots.length,available:free.filter(s=>s.id.startsWith(letter)).length}
 })
 const busy=data.slots.filter(s=>s.state==='busy'||occupied.has(s.id)).length
 const priority=service!=='Standard'
 const best=mode==='book'&&service?(priority?free[0]:free.at(-1)):null
 function reset(next){
   read(null);modeTo(next);upload(null);type('');describe('');report('');select('Standard')
 }
 async function send(endpoint,values){
   const start=performance.now()
   wait(true);report('');version.current++
   try{
     const form=new FormData()
     for(const [k,v] of Object.entries(values))if(v!=null)form.append(k,v)
     const res=await fetch('/api/'+endpoint,{method:'POST',body:form})
     const result=await res.json()
     if(!res.ok)throw Error(result.error||'Opération refusée')
     if(endpoint==='entrance'){
       read({...result,ms:Math.round(performance.now()-start)})
       upload(values.image);type(result.plate)
       select(result.service||'Standard')
       describe(result.plate?'Vérifiez le numéro, la lettre et le code régional.':'Lecture incertaine. Saisissez le matricule.')
     }else{
       set(result);tick(result.now)
       if(['book','exit'].includes(values.action)){
         show(result.visits.find(v=>v.id===result.changed))
         reset('book')
       }
     }
   }catch(e){report(e instanceof SyntaxError?'API indisponible':e.message)}
   finally{wait(false)}
 }
 function assign(action,id,slot){
   send('assign',{action,id,slot,...(['book','exit'].includes(action)?{plate,rate,service,image:photo}:{})})
 }
 const booking=mode==='book'
 return <main>
 <header><strong><i>P</i> Parc / Supervision</strong><span>CAM 01　•　{total} places</span></header>
 <section><h1>État du parking</h1><label className="scan">↑　Actualiser la vue aérienne
 <input hidden disabled={pending} type="file" accept="image/jpeg,image/png" onChange={e=>{if(e.target.files[0])send('scan',{image:e.target.files[0]});e.target.value=''}}/></label></section>
 {message&&<p role="alert">{message}</p>}
 <div className="stats">{[['Disponibles',free.length],['Réservées',Object.keys(reserved).length-occupied.size],['Occupées',busy],['À vérifier',total-free.length-busy-Object.keys(reserved).length+occupied.size]].map(([label,value])=><article key={label}>{label}<b>{value}</b></article>)}</div>
 <div className="grid"><article>
 <section><strong>Plan du parking</strong><small>{data.image?'Dernière analyse':'Image de référence'}</small></section>
 <svg viewBox="0 0 750 450" aria-label="Plan des places">
 <image href={data.image||'/reference.jpg'} width="750" height="450" preserveAspectRatio="none"/>
 {lines.map(line=><g key={line.letter} transform={'translate('+line.x+' 12)'}>
 <rect width="73" height="32" rx="5" fill="#102b32"/>
 <text x="36" y="13" textAnchor="middle">Ligne {line.number} · {line.letter}</text>
 <text x="36" y="26" textAnchor="middle" style={{fill:'#86f4ce',fontSize:10}}>{line.available}/{line.total} dispo.</text>
 </g>)}
 {data.slots.map(s=><g key={s.id} transform={'translate('+s.x+' '+s.y+')'}>
 <title>{s.id+' · HOG '+s.hog+' · YOLO '+Math.round(s.coverage*100)+'%'}</title>
 <rect width="74" height="27" rx="3" fillOpacity={reserved[s.id] ? 0.65 : 0.24} strokeWidth={best===s?4:1.5} fill="currentColor" stroke="currentColor" style={{color:best===s?'#fff':occupied.has(s.id)?'#ff584f':reserved[s.id]?'#398aff':s.state==='free'?'#20ffae':s.state==='busy'?'#ff584f':'gold'}}/>
 <rect width="29" height="16" fill="#102029" rx="3"/><text x="3" y="12">{s.id}</text></g>)}
 <text x="431" y="442">SORTIE ↓</text></svg>
 <div className="legend">{['Libre','Réservée','Occupée','À vérifier','Suggestion'].map(l=><span key={l}>{l}</span>)}</div>
 </article><article>
 <nav>{['book','exit'].map(m=><button key={m} disabled={pending} aria-pressed={mode===m} onClick={()=>{if(mode!==m)reset(m)}}>{m==='book'?'Réserver':'Sortie'}</button>)}</nav>
 <label className="upload">Photo de la plaque marocaine {booking?'':'à la sortie'}
 <input key={mode} disabled={pending} type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
   const image=e.target.files[0]
   if(image){reset(mode);send('entrance',{image,mode})}
 }}/></label>
 <small>{pending?'Traitement en cours…':hint||'Cadrez la plaque de près · JPG, PNG ou WebP, 8 Mo max.'}</small>
 <label>Matricule<input dir="ltr" disabled={pending||!photo} placeholder="12345 B 00" value={plate} onChange={e=>type(e.target.value)}/></label>
 {reading&&<div className="reading">
 <small>{reading.plate?'Lecture':'Tentative'} en {reading.ms} ms</small>
 {complete?<output dir="ltr">{formatted(plate).split(' ').map((part,i)=><span key={i}>{part}</span>)}</output>:<p>Matricule incomplet · ex. 12345 B 00</p>}
 </div>}
 {booking?<><section className="pair">
 <label>Véhicule<select disabled={pending} value={service} onChange={e=>select(e.target.value)}><option value="">À identifier</option>{['Standard','Ambulance','Police','Pompiers','Autre service prioritaire'].map(v=><option key={v}>{v}</option>)}</select></label>
 <label>DH / heure<input type="number" min=".01" step=".01" value={rate} onChange={e=>price(e.target.value)}/></label></section>
 <section className="pick"><strong>{best?.id||'—'}</strong>{best?'Place proposée · 20 min':service?'Aucune disponibilité':'Précisez le véhicule'}</section>
 {match&&<p>Véhicule déjà enregistré · {match.slot}</p>}
 <button disabled={!best||pending||!data.reserved||!photo||!complete||match||!(rate>0)} onClick={()=>assign('book',null,best.id)}>Confirmer l’attribution</button></>:<>
 {correction&&!match?<div className="repair">
 <p>Place {correction.slot} · La photo de réservation indique {formatted(plate)}. Le matricule enregistré est {correction.plate}.</p>
 <button disabled={pending} onClick={()=>send('assign',{action:'correct',id:correction.id,plate})}>Corriger le matricule de {correction.slot}</button>
 </div>:photo&&complete&&<p>{match?.entered?match.slot+' · Entrée le '+date(match.entered)+' · '+money(match.rate)+'/h':match?'Entrée à confirmer':'Aucun véhicule correspondant'}</p>}
 <button disabled={pending||!match?.entered||!photo} onClick={()=>assign('exit',match.id)}>Confirmer la sortie</button></>}
 </article></div>
 <article><strong>Véhicules en cours · {active.length}</strong>
 {!active.length&&!Object.keys(reserved).length&&<p>Aucune réservation en cours.</p>}
 {Object.keys(reserved).filter(slot=>!active.some(v=>v.slot===slot)).map(slot=><section key={slot}>{slot} · {reserved[slot]}<button disabled={pending} onClick={()=>assign('legacy',null,slot)}>Libérer</button></section>)}
 {active.map(v=><section className="row" key={v.id}><strong>{v.slot}　{formatted(v.plate)}</strong><span>{v.service}</span>
 {v.entered?<span>Entrée le {date(v.entered)}</span>:<><em>Réservée · {duration(Math.max(0,v.booked+1200-now))}</em>
 <button disabled={pending||now>=v.booked+1200} onClick={()=>assign('enter',v.id)}>Confirmer l’entrée</button>
 <button className="light" disabled={pending} onClick={()=>assign('cancel',v.id)}>Annuler</button></>}
 <button className="light" onClick={()=>show(v)}>Devis</button></section>)}</article>
 <article className="history"><strong>Historique</strong><table><thead><tr>{['Place','Matricule','Réservation','Entrée','Sortie','Statut','Total'].map(h=><th key={h}>{h}</th>)}</tr></thead>
 <tbody>{visits.filter(v=>v.closed).map(v=><tr key={v.id}><td>{v.slot}</td><td>{formatted(v.plate)}</td><td>{date(v.booked)}</td><td>{date(v.entered)}</td><td>{date(v.exited)}</td><td>{v.closed}</td><td>{v.exited?<button className="light" onClick={()=>show(v)}>{money(v.amount)}</button>:'—'}</td></tr>)}</tbody></table></article>
 {ticket&&<div className="overlay"><article role="dialog" aria-modal="true" aria-label="Document de stationnement">
 <div className="slip">
 <strong>PARC</strong>
 <div>{ticket.exited?'REÇU':'DEVIS'} Nº {ticket.id}</div>
 <h2>PLACE {ticket.slot}<br/>{formatted(ticket.plate)}</h2>
 <div>{ticket.service}</div>
 <dl>{[['Réservation',ticket.booked],['Entrée',ticket.entered],['Sortie',ticket.exited],['Limite d’arrivée',!ticket.entered&&ticket.booked+1200]].map(([label,t])=>t?<div key={label}><dt>{label}</dt><dd>{date(t)}</dd></div>:null)}</dl>
 <div>Tarif {money(ticket.rate)} / h</div>
 {ticket.exited&&<div>Durée {duration(ticket.exited-ticket.entered)}</div>}
 <footer>{ticket.exited?'TOTAL':'ESTIMATION POUR 1 H'}
 <b>{money(ticket.exited?ticket.amount:ticket.rate)}</b></footer>
 {!ticket.exited&&<div>Prix final selon la durée réelle dès l’entrée.</div>}
 </div>
 <section><button onClick={()=>window.print()}>Imprimer</button><button className="light" onClick={()=>show(null)}>Fermer</button></section>
 </article></div>}
 </main>
}
