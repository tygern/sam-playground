import '../components/review-share.js'
import {LitElement,html,nothing} from 'lit'

import {bindReviewKeys,shortcutBar} from '../lib/review-keys.js'

const viewKeys='asdf'
const dir='/api/experiments/round2/cases/'

import {ratings} from '../lib/reviews.js'
class RoundCases extends LitElement{
 static properties=Object.fromEntries('data i z zoom blind holdout hybrid votes error active showKeys hideOutlines'.split(' ').map(k=>[k,{state:true}]))
 createRenderRoot(){return this}
 async connectedCallback(){
   super.connectedCallback()
   this.active=0
   this.unbind=bindReviewKeys(this,'.crops',()=>({
     arrowleft:()=>this.go(this.i-1),arrowright:()=>this.go(this.i+1),
     p:()=>this.resetZ(),
     '0':()=>this.rate(''),
     ...Object.fromEntries([...viewKeys].map((key,i)=>[key,()=>this.active=i])),
     ...Object.fromEntries(ratings.map((v,i)=>[i+1,()=>this.rate(v)]))
   }))
   this.storageKey=this.getAttribute('batch')+':ratings'
   try{
     const r=await fetch(dir+'index.json')
     this.data=await r.json()
     Object.assign(this,{blind:true,holdout:false,hybrid:'H8',zoom:1,votes:JSON.parse(localStorage.getItem(this.storageKey)||'{}')})
     const params=new URLSearchParams(location.search)
     const i=Number(params.get('case'))-1
     const method=params.get('method')
     if(this.data.cases[i]){
       this.holdout=this.data.cases[i].holdout
       if(this.data.methods.includes(method)&&!['Cellpose','CP07','D4'].includes(method))this.hybrid=method
       this.go(this.list.findIndex(c=>c.i===i))
       this.active=Math.max(0,this.methodsFor(this.list[this.i]).indexOf(method))
       await this.updateComplete
       this.scrollIntoView()
     }else this.go(0)
   }catch{this.error=true}
 }
 disconnectedCallback(){
   this.unbind()
   super.disconnectedCallback()
 }
 resetZ(){this.z=this.list[this.i].z}
 rate(value){
   const c=this.list[this.i]
   this.save(c.i+'/'+this.methodsFor(c)[this.active],value)
 }
 get list(){return this.data.cases.map((c,i)=>({...c,i})).filter(c=>c.holdout===this.holdout)}
 go(n){
   const list=this.list
   this.i=(n+list.length)%list.length
   this.z=list[this.i].z
 }
 save(id,value){
   const votes={...this.votes}
   if(value)votes[id]=value
   else delete votes[id]
   this.votes=votes
   localStorage.setItem(this.storageKey,JSON.stringify(votes))
 }
 export(){
   const rows=['case,x,y,z,group,holdout,method,rating']
   for(const [id,rating] of Object.entries(this.votes)){
     const [i,method]=id.split('/')
     const c=this.data.cases[i]
     rows.push([+i+1,c.x,c.y,c.z+1,c.group,c.holdout,method,rating].join(','))
   }
   const a=document.createElement('a')
   a.href=URL.createObjectURL(new Blob([rows.join('\n')],{type:'text/csv'}))
   a.download='round2-review.csv'
   a.click()
   setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
 methodsFor(c){
   const methods=['Cellpose','CP07','D4',this.hybrid]
   // Stable per-case order so toggling names preserves each column.
   let seed=Math.imul(c.i+1,2654435761)>>>0
   for(let n=3;n>0;n--){
     seed=(Math.imul(seed,1664525)+1013904223)>>>0
     const j=Math.floor(seed/2**32*(n+1))
     ;[methods[n],methods[j]]=[methods[j],methods[n]]
   }
   return methods
 }
 render(){
   if(this.error)return html`<p>Could not open review data.</p>`
   if(!this.data)return nothing
   const list=this.list,c=list[this.i],path=dir+c.i+'-'
   const methods=this.methodsFor(c)
   const pos=100*this.z/((this.data.depth||9)-1)+'% 0'
   return html`<section>
    <h2>Disagreement review · ${this.i+1} / ${list.length} <small>${Object.keys(this.votes).length} ratings on this browser</small></h2>
    <review-share></review-share>
    <div class="summary">
     <button @click=${()=>this.go(this.i-1)}>← Previous</button>
     <button @click=${()=>this.go(this.i+1)}>Next →</button>
     <label><input type="checkbox" .checked=${this.blind} @change=${e=>this.blind=e.target.checked}>Hide names</label>
     <label><input type="checkbox" .checked=${this.holdout} @change=${e=>{this.holdout=e.target.checked;this.go(0)}}>Holdout set</label>
     <button @click=${this.export}>Export ratings</button>
    </div>
    <div class="controls"><select aria-label="Fourth method" @change=${e=>this.hybrid=e.target.value}>
      ${this.data.methods.filter(k=>k.startsWith('H')||k==='P1-D4').map(k=>html`<option .selected=${k===this.hybrid}>${k}</option>`)}</select>
     <label>Review Z · ${this.z+1} / ${this.data.depth||9}<input type="range" min="0" max=${(this.data.depth||9)-1} .value=${String(this.z)} @input=${e=>this.z=e.target.valueAsNumber}></label>
     <label>Zoom · ${this.zoom}×<input type="range" min="1" max="3" step=".5" .value=${String(this.zoom)} @input=${e=>this.zoom=e.target.valueAsNumber}></label></div>
    ${shortcutBar(this,[['A S D F','Select a view'],...ratings.map((v,i)=>[i+1,v])])}
    <div class="crops">${['raw',...methods].map((name,j)=>{
      const id=c.i+'/'+name,title=j===0?'Original':this.blind?'View '+j:name
      return html`<div class=${j===this.active+1?'selected-view':''}>
       ${j?html`<button class="view-pick" aria-pressed=${this.active===j-1} aria-keyshortcuts=${viewKeys[j-1]} @click=${()=>this.active=j-1}><kbd>${viewKeys[j-1].toUpperCase()}</kbd> ${title}</button>`:html`<strong>Original</strong>`}
       <div class="crop" @click=${()=>{if(j)this.active=j-1}} style="--planes:${this.data.depth||9}">
       <div style=${'transform:scale('+this.zoom+');background-image:url('+path+'raw.png);background-position:'+pos}></div>
       ${j?html`<div class="outline" ?hidden=${this.hideOutlines} style=${'transform:scale('+this.zoom+');mask-image:url('+path+name+'.png);mask-position:'+pos}></div>`:nothing}
       </div>${j?html`<select aria-label=${'Rate '+title} @focus=${()=>this.active=j-1} @change=${e=>this.save(id,e.target.value)}>
       ${['',...ratings].map(v=>html`<option value=${v} .selected=${(this.votes[id]||'')===v}>${v||'Rate…'}</option>`)}</select>`:nothing}</div>`
    })}</div>
    <div class="rating-keys"><strong role="status">${this.blind?'View '+(this.active+1):methods[this.active]}</strong>
     ${ratings.map((v,i)=>html`<button aria-keyshortcuts=${i+1} aria-pressed=${this.votes[c.i+'/'+methods[this.active]]===v} @click=${()=>this.rate(v)}><kbd>${i+1}</kbd> ${v}</button>`)}
     <button aria-keyshortcuts="0" @click=${()=>this.rate('')}><kbd>0</kbd> Clear</button>
    </div>
    <p>Review the center of each crop across depth. Study case ${c.i+1} · X ${c.x} · Y ${c.y} · Original signal shown at 3× display brightness. ${this.blind?'':c.group}</p>
   </section>`
 }
}
customElements.define('round-cases',RoundCases)
