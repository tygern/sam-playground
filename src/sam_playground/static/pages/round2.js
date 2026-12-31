import {pct} from '../lib/format.js'
import {LitElement, html, nothing} from 'lit'
import "../components/round2-cases.js"

const root='/api/experiments/round2/'
const clock=t=>new Date(t*1000).toLocaleTimeString([],{hour:'numeric',minute:'2-digit'})
const duration=s=>s<60?Math.round(s)+'s':s<3600?Math.ceil(s/60)+'m':Math.floor(s/3600)+'h '+Math.floor(s%3600/60)+'m'
const refs={Cellpose:'3D baseline',CP07:'XY flow smoothing',D4:'“White blob” · tile contrast',H1:'Cellpose + A2 gap filling'}

class RoundReport extends LitElement{
 static properties=Object.fromEntries('data power error field z left right alpha recipe onInput'.split(' ').map(k=>[k,{state:true}]))
 createRenderRoot(){return this}
 connectedCallback(){
   super.connectedCallback()
   Object.assign(this,{field:'Dense',z:4,left:'Cellpose',right:'D4',alpha:90,recipe:'P1',onInput:false})
   this.load()
   this.timer=setInterval(()=>this.load(),10000)
 }
 disconnectedCallback(){clearInterval(this.timer);super.disconnectedCallback()}
 async load(){
   try{
     const res=await fetch(root+'progress.json',{cache:'no-store'})
     if(!res.ok)throw Error()
     this.data=await res.json()
     if(!Object.hasOwn(this.data.fields,this.field))this.field=Object.keys(this.data.fields)[0]
     this.z=Math.min(this.z,(this.data.depth||9)-1)
     if(this.data.phase==='Finished'){this.power=null;this.error=false;return}
     const power=await fetch(root+'power.json',{cache:'no-store'})
     if(power.ok)this.power=await power.json()
     this.error=false
   }catch{this.error=true}
 }
 recipeName(id){
   const [gamma,xyz]=this.data.recipes[id]
   return id==='P0'?'P0 · Original 8-bit':id+' · γ '+gamma+' · '+xyz.join('/')
 }
 panel(side){
   const id=this[side]
   const path='-'+this.field+'-'+this.z+'.png'
   const d=this.data
   const options=Object.entries({...d.references,...d.rows}).filter(([,r])=>r.state==='done')
   const mask=(d.references[id]?'/api/experiments/':root)+id+path
   const base=side&&!this.onInput?'/api/experiments/raw':root+this.recipe
   return html`<div class="pane">
   ${side?html`<select aria-label=${side+' result'} @change=${e=>this[side]=e.target.value}>
     ${options.map(([key,r])=>html`<option value=${key} .selected=${id===key}>${key} · ${refs[key]||r.description}</option>`)}</select>`:
   html`<select aria-label="Input recipe" @change=${e=>this.recipe=e.target.value}>
     ${Object.keys(d.recipes).map(k=>html`<option value=${k} .selected=${this.recipe===k}>${this.recipeName(k)}</option>`)}</select>`}
   <div class="photo"><img alt=${side?'Original with '+id:'Input '+this.recipe} src=${base+path}>
   ${side?html`<div style=${'opacity:'+this.alpha/100+';mask-mode:luminance;mask-image:url('+mask+')'}></div>`:nothing}</div></div>`
 }
 table(rows){
   return html`<div class="scroll"><table><thead><tr>
   ${['Method','Status','Objects','One plane','Median µm³','Coverage','Dice vs CP','Time'].map(k=>html`<th>${k}</th>`)}
   </tr></thead><tbody>${Object.entries(rows).map(([id,r])=>{
     const changes=r.changes,p=r.settings.recipe
     return html`<tr class=${r.state==='running'?'current':''}>
     <td class="method"><b>${r.state==='done'?html`<button title="Show in right panel" @click=${()=>{
       this.right=id
       if(p)this.recipe=p
       this.querySelector('.compare').scrollIntoView()
     }}>${id}</button>`:id}</b> ${refs[id]||r.description}
     ${p?html`<small>${this.recipeName(p)}</small>`:nothing}
     ${changes?html`<small>${changes.split} splits · ${changes.merge} merges · ${changes.add} additions</small>`:nothing}
     ${r.error&&r.state!=='done'?html`<div class="failed">${r.error}</div>`:nothing}</td>
     <td>${r.state}</td><td>${r.count?.toLocaleString()??'—'}</td><td>${pct(r.single)}</td><td>${r.median??'—'}</td>
     <td>${pct(r.coverage)}</td><td>${pct(r.dice)}</td><td>${r.seconds!=null?duration(r.seconds):'~'+duration(r.estimate)}</td></tr>`
   })}</tbody></table></div>`
 }
 render(){
   const d=this.data
   if(!d)return html`<p>${this.error?'Waiting for local run data. Retrying every 10 seconds.':'Loading round 2…'}</p>`
   const now=Date.now()/1000,rows=Object.values(d.rows),active=d.rows[d.current]
   const done=rows.filter(r=>r.state==='done'),failed=rows.filter(r=>r.state==='error').length
   const total=rows.reduce((s,r)=>s+r.estimate,0)
   const fraction=active?.state==='running'&&d.total?d.done/d.total:0
   const work=done.reduce((s,r)=>s+r.estimate,0)+fraction*(active?.estimate||0)
   const stale=active&&now-d.updated>1200
   return html`<header><img src="icon.svg" width="34" alt=""><h1>Round 2 · Preprocessing and hybrids</h1>
   <nav><a class="switch" href="experiments.html">Round 1</a><a class="switch" href="/?lif">LIF viewer</a></nav></header>
   <section class="status" aria-live="polite">
    <div><strong>${d.current?d.current+' · ':''}${d.phase}</strong>
    ${d.total?html`<span> ${d.done} / ${d.total} ${active?.settings.model==='cellpose'?'blocks':active?.settings.model==='hybrid'?'proposals':'tiles'}</span>`:nothing}
    <small>${done.length} of ${rows.length} complete · ${pct(work/total)} of estimated work ${failed?' · '+failed+' failed':''}</small></div>
    <div>Started ${clock(d.start)} · Target ${clock(d.target)}<small>No cutoff · Last checkpoint ${clock(d.updated)} ${this.power?' · '+this.power.charge+'% battery':''}</small></div>
    <progress aria-label="Estimated work completed" max=${total} value=${work}></progress>
    ${this.error||stale||failed?html`<div class="alert">${this.error?'Reconnecting…':stale?'No new checkpoint in 20 minutes.':'See failed trials below.'}</div>`:nothing}
   </section>
   <section class="compare"><h2>Matched previews <small>Matched fields · 256 × 256 px</small></h2>
    <p>Choose a preview on the left and two completed runs. P1–P7 apply brightening gamma, Gaussian blur in X/Y/Z voxels, then stretch 10–255 to 0–255.</p>
    <div class="controls"><select aria-label="Region" @change=${e=>this.field=e.target.value}>${Object.entries(d.fields).map(([key,[x,y]])=>html`<option value=${key} .selected=${this.field===key}>${key} · X ${x} Y ${y}</option>`)}</select>
    <label>Z plane <output>${this.z+1} / ${d.depth||9}</output><input type="range" min="0" max=${(d.depth||9)-1} .value=${String(this.z)} @input=${e=>this.z=e.target.valueAsNumber}></label>
    <label>Outline opacity <output>${this.alpha}%</output><input type="range" min="0" max="100" .value=${String(this.alpha)} @input=${e=>this.alpha=e.target.valueAsNumber}></label></div>
    <div class="panels">${this.panel(null)}${this.panel('left')}${this.panel('right')}</div>
    <div class="summary"><label><input type="checkbox" @change=${e=>this.onInput=e.target.checked}>Use preview under both outlines</label>
    <p>${this.onInput?'Shared background · '+this.recipe:'Outlines on original signal with display contrast'}</p></div>
   </section>
   ${d.cases?html`<round-cases batch=${d.batch}></round-cases>`:html`<section><h2>Disagreement review</h2><p>Matched crops and blind ratings will appear here after H8. The sample includes disagreements, preprocessing changes and random fields.</p></section>`}
   <section class="runs"><h2>Whole-volume queue ${done.length?html`<a href="/api/experiments/round2/metrics.csv" download>Metrics CSV ↓</a>`:nothing}</h2>
   <p>Select a completed ID to compare it on the right. Times marked ~ are estimates. Dice measures foreground agreement with original Cellpose. Splits and merges count edits, not confirmed corrections.</p>
   ${this.table(d.rows)}
   <h2>Round 1 references</h2>${this.table(d.references)}</section>`
 }
}
customElements.define('round-report',RoundReport)
