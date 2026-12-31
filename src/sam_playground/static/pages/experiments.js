import {pct} from '../lib/format.js'
import {LitElement,html,nothing} from 'lit'
const time=s=>s==null?'—':new Date(s*1000).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'})
const names={
 Cellpose:'Cellpose baseline', SAM:'SAM 3.1 baseline', CP1:'More permissive · −1',
 CP2:'More selective · +1',CP3:'Smooth 3D flows',H1:'Cellpose + A2 candidates',
 B1:'Local contrast',B2:'Background subtraction',B3:'Gamma 0.6',B4:'Subtract + local contrast',B5:'Stack-wide contrast',
 C1:'Adjacent planes',C2:'Mean + max projection',C3:'Raw + contrast + subtraction',
 E1:'A2 · 5% confidence',E2:'A2 · 15% confidence',E3:'A2 · 50 px minimum, 5% maximum',
 E4:'A2 · 10% Z overlap',E5:'A2 · 30% overlap, ≥2 planes',E6:'A2 · cross-scale agreement'
}
function describe(k,c){
 if(c.model==='cellpose' && !names[k]){
   const params=[]
   if(c.threshold) params.push('Threshold '+c.threshold)
   if(c.smoothing) params.push('Smooth Z/Y/X '+c.smoothing.join('/'))
   if(c.min_size!==15) params.push('Min '+c.min_size+' voxels')
   if(c.iterations!==200) params.push(c.iterations+' iterations')
   return params.join(' · ')
 }
 return names[k] || (k.startsWith('A')?c.size+' px · '+c.overlap+' px overlap':'“'+c.prompt+'”')
}
const columns={'count':'Objects',single:'One plane',median:'Median µm³',coverage:'Coverage',dice:'Dice vs CP',seams:'Seam changes',seconds:'Minutes'}
const instanceCols={objects:'Objects',matched:'Matched',lost:'Removed',added:'Added',merges:'Possible merges',splits:'Possible splits',baseline_voxels_kept:'Retained'}
const fmt=(k,n)=>n==null?'—':(k==='count'||(k in instanceCols && k!=='baseline_voxels_kept'))?n.toLocaleString():k==='seconds'?(n/60).toFixed(1):k==='median'?n.toFixed(1):pct(n)
class TrialReport extends LitElement{
 static properties=Object.fromEntries('data power instances mode field z left right alpha sort asc error'.split(' ').map(k=>[k,{state:true}]))
 createRenderRoot(){return this}
 connectedCallback(){
   super.connectedCallback()
   this.field='Dense';this.z=4;this.left='Cellpose';this.right='SAM';this.alpha=85
   this.load()
   this.timer=setInterval(()=>this.load(),15000)
 }
 disconnectedCallback(){clearInterval(this.timer);super.disconnectedCallback()}
 async load(){
   try{
     const response=await fetch('/api/experiments/progress.json',{cache:'no-store'})
     if(!response.ok)throw Error()
     const d=await response.json()
     const sweep=await fetch('/api/experiments/cp-progress.json',{cache:'no-store'})
     if(sweep.ok){
       const cp=await sweep.json()
       if(cp.batch===d.batch){
         d.sweep=cp
         Object.assign(d.rows,cp.rows)
       }
     }
     if(!this.instances && Object.values(d.rows).every(r=>r.state==='done')){
       const stats=await fetch('/api/experiments/instances.json')
       if(stats.ok)this.instances=await stats.json()
     }
     if(!Object.hasOwn(d.fields,this.field))this.field=Object.keys(d.fields)[0]
     this.z=Math.min(this.z,(d.depth||9)-1)
     this.data=d
     this.error=false
     if(this.data.phase==='Finished'){this.power=null;this.error=false;return}
     const power=await fetch('/api/experiments/power.json',{cache:'no-store'})
     if(power.ok)this.power=await power.json()
   } catch {this.error=true}
 }
 panel(side){
   const id=side?this[side]:'raw'
   const path='-'+this.field+'-'+this.z+'.png'
   return html`<div class="pane">
     ${side?html`<select aria-label=${side+' result'} .value=${id} @change=${e=>this[side]=e.target.value}>
     ${Object.entries(this.data.rows).filter(([,r])=>r.state==='done').map(([key,r])=>html`<option value=${key} .selected=${key===id}>${key} · ${describe(key,r.settings)}</option>`)}
     </select>`:html`<strong>Original</strong>`}
     <div class="photo"><img alt="Original signal" src="/api/experiments/raw${path}">
     ${side?html`<div style="opacity:${this.alpha/100}; mask-image:url('/api/experiments/${id}${path}'); mask-mode:luminance"></div>`:nothing}</div>
   </div>`
 }
 render(){
   const d=this.data
   if(!d)return html`<p>${this.error?'No experiment data available.':'Loading experiments…'}</p>`
   const cp=d.sweep
   const byObject=this.mode && this.instances
   const cols=byObject?instanceCols:columns
   const rows=Object.entries(d.rows).map(([k,r])=>[k,byObject?{...r,...this.instances[k]}:r]), finished=rows.filter(([,r])=>r.state==='done').length
   if(this.sort)rows.sort(([,a],[,b])=>{
     const x=a[this.sort],y=b[this.sort]
     return x==null?Number(y!=null):y==null?-1:(this.asc?1:-1)*(x-y)
   })
   return html`<header><img src="/static/icon.svg" width="34"><h1>Overnight experiments</h1>
      <nav><a class="switch" href="round2.html">Round 2 →</a><a class="switch" href="methods.html">Methods</a><a class="switch" href="/?lif">LIF viewer</a></nav></header>
   ${this.instances?html`<section class="findings"><div>
     <h2>Review the disagreements</h2>
     <p>Compare objects removed by size filtering, possible merges and hybrid additions across depth.</p>
     </div><a class="switch" href="review.html">Review 60 cases →</a></section>`:nothing}
   ${finished===rows.length?nothing:html`<section class="status">
     ${this.power?.paused&&Date.now()/1000-this.power.updated<45?html`<p role="alert">Paused for charging · ${this.power.charge}%</p>`:nothing}
     <div><strong>${d.current?d.current+' · ':''}${d.phase}</strong>
      ${d.total?html`<span> ${d.done} / ${d.total} ${d.current?.startsWith('CP')?'blocks':'tiles'}</span>`:nothing}
      <small>${finished} / ${rows.length} results available · includes two baselines</small></div>
     <div>Target ${time(d.target)} · No time limit<small>${this.error?'Reconnecting…':'Last checkpoint '+time(d.updated)}</small></div>
     <progress max=${rows.length} value=${finished+(d.total&&d.rows[d.current]?.state!=='done'?d.done/d.total:0)}></progress>
   </section>`}
   ${cp&&finished!==rows.length?html`<section class="status">
     <div><strong>Cellpose · CPU sweep</strong> <span>${cp.current?cp.current+' · '+cp.done+' / '+cp.total+' blocks':cp.phase}</span>
     <small>${Object.values(cp.rows).filter(r=>r.state==='done').length} / ${Object.keys(cp.rows).length} cached-flow trials complete</small></div>
     <div>Last checkpoint ${time(cp.updated)}<small>${cp.phase}</small></div>
     <progress max=${Object.keys(cp.rows).length} value=${Object.values(cp.rows).filter(r=>r.state==='done').length+(cp.total&&cp.rows[cp.current]?.state!=='done'?cp.done/cp.total:0)}></progress>
   </section>`:nothing}
   <section class="compare"><h2>Whole field <small>256 × 256 px · same coordinates</small></h2>
     <div class="controls">
       <select aria-label="Region" @change=${e=>this.field=e.target.value}>${Object.entries(d.fields).map(([field,[x,y]])=>html`<option value=${field} .selected=${this.field===field}>${field} · X ${x} Y ${y}</option>`)}</select>
       <label>Z plane <output>${this.z+1} / ${d.depth||9}</output><input type="range" min="0" max=${(d.depth||9)-1} .value=${String(this.z)} @input=${e=>this.z=e.target.valueAsNumber}></label>
       <label>Outline opacity <output>${this.alpha}%</output><input type="range" min="0" max="100" .value=${String(this.alpha)} @input=${e=>this.alpha=e.target.valueAsNumber}></label>
     </div>
     <div class="panels">${this.panel(null)}${this.panel('left')}${this.panel('right')}</div>
   </section>
   <section class="runs"><h2>Whole-field measurements
   ${this.instances?html`<button @click=${()=>{this.mode=!this.mode;this.sort=null}}>${byObject?'Show volume metrics':'Compare objects'}</button>
   <a href="/api/experiments/instances.csv" download>Objects CSV ↓</a>`:nothing} <a href="/api/experiments/metrics.csv" download>Main CSV ↓</a>
   ${cp&&Object.values(cp.rows).some(r=>r.state==='done')?html`<a href="/api/experiments/cp-metrics.csv" download>Cellpose sweep CSV ↓</a>`:nothing}</h2>
   ${byObject?html`<p>Compared with baseline Cellpose. Matched pairs overlap by more than 50% of their union. Removed and added labels have under 10% coverage by the other method. Retained measures the share of baseline foreground preserved. <a href="review.html">Merge criteria and examples</a></p>`:html`<p>Click a metric to sort. Dice measures foreground overlap with Cellpose. Seam changes measure how often adjacent foreground pixels across tile edges have different labels. Neither measures accuracy.</p>`}
   <div class="scroll"><table><thead><tr><th>Experiment</th><th>Status</th>
   ${Object.entries(cols).map(([key,label])=>html`<th><button @click=${()=>{this.asc=this.sort===key?!this.asc:false;this.sort=key}}>${label} ${this.sort===key?(this.asc?'↑':'↓'):''}</button></th>`)}</tr></thead>
   <tbody>${rows.map(([key,row])=>html`<tr class=${key===d.current||key===cp?.current?'current':''}>
   <td><a class="method-link" href="methods.html#${key}"><b>${key}</b></a> ${describe(key,row.settings)}</td>
   <td title=${row.error||''}>${row.state}</td>
   ${Object.keys(cols).map(k=>html`<td>${fmt(k,row[k])}</td>`)}</tr>`)}</tbody></table></div>
   <p>Times for replays and hybrids exclude the cost of their source runs. Measurements cover the full volume, including partial objects at its edges.</p></section>`
 }
}
customElements.define('trial-report',TrialReport)
