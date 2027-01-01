import '../components/review-share.js'
import {LitElement, html, nothing} from 'lit'

import {bindReviewKeys,shortcutBar} from '../lib/review-keys.js'

const dir='/api/experiments/review/'
const num=n=>n.toLocaleString('en-US')
class InstanceReview extends LitElement {
  static properties=Object.fromEntries('data error group i z gain alpha votes showKeys hideOutlines'.split(' ').map(k=>[k,{state:true}]))
  createRenderRoot(){return this}
  async connectedCallback(){
    super.connectedCallback()
    this.unbind=bindReviewKeys(this,'.inspect',()=>({
      arrowleft:()=>this.move(-1),arrowright:()=>this.move(1),
      '[':()=>this.changeGroup(-1),']':()=>this.changeGroup(1),
      p:()=>this.resetZ(),n:()=>this.nextUnrated(),
      '0':()=>this.vote(null),
      ...Object.fromEntries(this.choices.map((v,i)=>[i+1,()=>this.vote(v)]))
    }))
    this.alpha=90
    this.gain=3
    try{
      const r=await fetch(dir+'index.json')
      if(!r.ok) throw Error()
      this.data=await r.json()
      this.key='review:'+this.data.batch
      this.votes=JSON.parse(localStorage.getItem(this.key)||'{}')
      const url=new URLSearchParams(location.search)
      const g=this.data.groups.find(g=>g.trial===url.get('trial'))||this.data.groups[0]
      this.choose(g,Number(url.get('case')||6)-1)
    }catch{this.error='Review data unavailable. Generate the local review from the saved experiment results.'}
  }
  disconnectedCallback(){
    this.unbind()
    super.disconnectedCallback()
  }
  get choices(){return ['Cellpose',this.group.trial,'Neither','Unsure']}
  resetZ(){this.z=this.sample.z}
  changeGroup(step){
    const groups=this.data.groups
    const group=groups[(groups.indexOf(this.group)+step+groups.length)%groups.length]
    this.choose(group,Math.min(this.i,group.samples.length-1))
  }
  move(step){
    const next=this.i+step
    if(this.group.samples[next])this.choose(this.group,next)
    else{
      const groups=this.data.groups
      const group=groups[(groups.indexOf(this.group)+step+groups.length)%groups.length]
      this.choose(group,step>0?0:group.samples.length-1)
    }
  }
  choose(group,i){
    this.group=group
    this.i=group.samples[i]?i:0
    this.z=this.sample.z
    history.replaceState(null,'','?trial='+group.trial+'&case='+(this.i+1))
  }
  get sample(){return this.group.samples[this.i]}
  get id(){return this.group.trial+'-'+this.sample.label}
  vote(value){
    const votes={...this.votes}
    if(!value||value===votes[this.id])delete votes[this.id]
    else votes[this.id]=value
    localStorage.setItem(this.key,JSON.stringify(votes))
    this.votes=votes
  }
  nextUnrated(){
    const cases=this.data.groups.flatMap(g=>g.samples.map((s,i)=>({g,i,id:g.trial+'-'+s.label})))
    const start=cases.findIndex(c=>c.id===this.id)+1
    const next=[...cases.slice(start),...cases.slice(0,start)].find(c=>!this.votes[c.id])
    if(next)this.choose(next.g,next.i)
  }
  export(){
    const rows=['batch,trial,case,label_source,label,x,y,peak_z_1based,choice']
    for(const g of this.data.groups)g.samples.forEach((s,i)=>{
      const v=this.votes[g.trial+'-'+s.label]
      if(v) rows.push([this.data.batch,g.trial,i+1,g.kind==='lost'?'Cellpose':g.trial,s.label,s.x,s.y,s.z+1,v].join(','))
    })
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([rows.join('\n')+'\n'],{type:'text/csv'}))
    a.download='local-review.csv'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),3000)
  }
  pane(type,label){
    const base=dir+this.group.trial+'-'+this.i+'-'
    const pos=100*this.z/((this.data.depth||9)-1)+'% 0'
    return html`<div class="roi ${type}">
      <h3>${label}</h3>
      <div class="slice" style="--planes:${this.data.depth||9}">
        <div class="signal" style="background-image:url('${base}raw.png');background-position:${pos};filter:brightness(${this.gain})"></div>
        ${type==='raw'?nothing:html`<div class="edges" style="mask-image:url('${base+type}.png');mask-position:${pos};opacity:${this.hideOutlines?0:this.alpha/100}"></div>`}
        <i title="Target location on the peak plane"></i>
      </div>
    </div>`
  }
  render(){
    if(!this.group)return html`<p>${this.error||'Loading review…'}</p>`
    const g=this.group,s=this.sample
    const count=Object.keys(this.votes).length,total=this.data.groups.reduce((n,g)=>n+g.samples.length,0)
    const selected=this.votes[this.id]
    const left=g.kind==='lost'?'Cellpose':g.trial
    return html`<header><img src="icon.svg" width="32"><h1>Instance review</h1>
      <span class="chip">Microscopy</span><nav><a class="switch" href="methods.html">Methods</a><a class="switch" href="experiments.html">All results</a></nav></header>
      <review-share></review-share>
      <div class="groups">${this.data.groups.map(t=>html`<button aria-pressed=${g===t} @click=${()=>this.choose(t,5)}>
      <b>${t.trial}</b> ${t.title}<small>${num(t.total)} flagged</small></button>`)}</div>
      <section class="inspect">
       <div class="head"><h2>${g.question}</h2><small role="status">${g.trial} · Case ${this.i+1} / ${g.samples.length} · ${count} / ${total} reviewed</small></div>
       <p>${num(g.total)} flagged · ${num(g.one)} appear on a single plane · ${num(g.end)} touch a stack end.</p>
       <div class="sequence"><small>Low contrast</small>
         ${g.samples.map((r,i)=>html`<button aria-pressed=${this.i===i} class=${this.votes[g.trial+'-'+r.label]?'rated':''} @click=${()=>this.choose(g,i)}>${i+1}</button>`)}
         <small>High contrast</small>
       </div>
       ${shortcutBar(this,[...this.choices.map((v,i)=>[i+1,v]),['N','Next unrated'],['[ ]','Change group']])}
       <div class="views">${this.pane('raw','Original signal')}${this.pane('base','Cellpose baseline')}${this.pane('trial',g.trial+' · candidate')}</div>
       <div class="details"><span>${left} #${s.label} · ${num(s.voxels)} voxels · ${s.planes} Z ${s.planes===1?'plane':'planes'}${s.end?' · touches stack end':''}</span>
       <span>X ${s.x} · Y ${s.y} · contrast ${s.contrast}</span></div>
       <div class="adjust">
         <label>Z plane <output>${this.z+1} / ${this.data.depth||9}</output><input type="range" min="0" max=${(this.data.depth||9)-1} .value=${String(this.z)} @input=${e=>this.z=e.target.valueAsNumber}></label>
         <button @click=${()=>this.z=s.z}>Peak Z ${s.z+1}</button>
         <label>Display gain <output>${this.gain}×</output><input type="range" min="1" max="8" step="0.25" .value=${String(this.gain)} @input=${e=>this.gain=e.target.valueAsNumber}></label>
         <label>Outlines <output>${this.alpha}%</output><input type="range" min="0" max="100" .value=${String(this.alpha)} @input=${e=>this.alpha=e.target.valueAsNumber}></label>
       </div>
       <div class="vote"><strong>Which looks closer?</strong>
       ${this.choices.map((v,i)=>html`<button aria-keyshortcuts=${i+1} aria-pressed=${v===selected} @click=${()=>this.vote(v)}><kbd>${i+1}</kbd> ${v}</button>`)}
       <button aria-keyshortcuts="N" ?disabled=${count===total} @click=${this.nextUnrated}><kbd>N</kbd> Next unrated →</button>
       <button ?disabled=${!count} @click=${this.export}>Export votes ↓</button></div>
       <p>Votes stay in this browser. Repeat a vote or press 0 to clear it. Original masks are unchanged.</p>
      </section>
      <section class="notes"><h2>How to read these cases</h2>
       <p>White ticks mark the center of a 96 × 96 px crop. At Peak Z the center is inside the flagged label on its largest cross-section. Contrast is the mean signal there minus the mean in a five-pixel band of nearby unlabeled pixels. Gain affects display only.</p>
       <p>Each group samples up to 12 positions across its contrast distribution, including extremes. Use these examples to find failure modes. They do not estimate accuracy. First and last planes may contain partial objects.</p>
       <p>Added or removed labels have under 10% of their volume covered by the other segmentation. A possible merge covers at least half of each of two or more baseline labels, each contributing at least 15% of its volume. Baseline labels may themselves be fragments.</p>
       <a href="/api/experiments/review/cases.csv" download>All flagged cases ↓</a> <a href="/api/experiments/instances.csv" download>All trial comparisons ↓</a></section>`
  }
}
customElements.define('instance-review',InstanceReview)
