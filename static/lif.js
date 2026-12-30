import {LitElement,html,nothing} from 'lit'

const api = '/api/lif'
const post = body => ({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
const clamp = (n,max) => Math.min(max,Math.max(0,Math.round(n)))
const colors = ['#4fffb8','#ff4493','#5a82ff']
const range = n => Array.from({length:n},(_,i)=>i)

class Plane extends LitElement {
  static properties = {source:{}, url:{state:true},failed:{state:true}}
  createRenderRoot(){return this}
  render(){return this.failed?html`<p role="alert">Preview failed</p>`:this.url?html`<img src=${this.url} alt="">`:html`<small>Loading…</small>`}
  clear(){
    clearTimeout(this.timer)
    this.controller?.abort()
    if(this.url) URL.revokeObjectURL(this.url)
    this.url = null
  }
  disconnectedCallback(){this.clear();super.disconnectedCallback()}
  updated(changed){
    if(!changed.has('source')) return
    this.clear()
    this.failed = false
    const [z,body] = JSON.parse(this.source)
    const {signal} = this.controller = new AbortController()
    this.timer = setTimeout(async()=>{
      try{
        const response = await fetch(api+'/preview?z='+z,{...post(body),signal})
        if(!response.ok) throw Error()
        const blob = await response.blob()
        if(!signal.aborted) this.url = URL.createObjectURL(blob)
      }catch{if(!signal.aborted) this.failed=true}
    },100)
  }
}
customElements.define('lif-plane',Plane)

class Workspace extends LitElement {
  static properties = Object.fromEntries(
    'a z t channels panel size cx cy names model prompt confidence threshold area first last job error opacity gain row'.split(' ').map(k=>[k,{state:true}]))
  createRenderRoot(){return this}
  connectedCallback(){
    super.connectedCallback()
    this.choose(this.files.find(a=>a.supported))
    this.panel='Channels'
    this.model='cellpose'
    this.prompt='nucleus'
    this.confidence=10
    this.threshold=0
    this.area=25
    this.history=new Map()
    this.opacity=55
    this.gain=1
    this.restore()
  }
  choose(a){
    if(!a) return
    this.a=a
    this.z=Math.floor(a.depth/2)
    this.row=50
    this.t=this.first=0
    this.last=a.depth-1
    this.cx=a.width/2
    this.cy=a.height/2
    this.size=0
    this.channels=[Math.max(0,Math.min(a.colors.length-1,(a.preferredChannel||1)-1))]
    this.key='lif-names/'+a.file+'/'+a.series
    this.names=JSON.parse(localStorage.getItem(this.key)||'{}')
    this.job=this.error=null
    this.history?.clear()
  }
  get busy(){return ['queued','running'].includes(this.job?.state)}
  get region(){
    const {file,series,width:w,height:h}=this.a
    const width=this.size||w,height=this.size||h
    return {file,series,t:this.t,channels:this.channels,width,height,
      x:clamp(this.cx-width/2,w-width),y:clamp(this.cy-height/2,h-height),scale:1}
  }
  get selection(){
    return {file:this.a.file,series:this.a.series,t:this.t,channels:this.channels,first:this.first,last:this.last}
  }
  get signature(){return this.keyFor(this.selection)}
  keyFor(s){return JSON.stringify([s.file,s.series,s.t,s.channels,s.first,s.last])}
  get match(){return this.job?.state==='done' && this.job.signature===this.signature}
  plane(view,max){
    const scale=Math.max(view.scale,Math.ceil(Math.max(view.width,view.height)/max))
    return html`<lif-plane .source=${JSON.stringify([this.z,{...view,scale}])}></lif-plane>`
  }
  toggle(i){
    if(this.busy) return
    const active=this.channels.includes(i)
    if(active && this.channels.length===1 || !active && this.channels.length===3) return
    this.channels=active?this.channels.filter(c=>c!==i):[...this.channels,i]
  }
  async restore(){
    if(!this.a) return
    const a=this.a
    try{
      const records=await fetch(api+'/jobs').then(r=>r.json())
      if(this.a!==a||this.busy) return
      const available=records.filter(j=>j.settings.file===a.file && j.settings.series===a.series &&
        j.settings.width===a.width && j.settings.height===a.height)
      for(const job of available){
        job.signature=this.keyFor(job.settings)
        if(!this.history.has(job.model)) this.history.set(job.model,job)
      }
      if(!available.length) return
      this.panel='Stack'
      this.selectModel(available[0].model)
      if(this.busy) this.follow(this.job)
    }catch{this.error="Couldn't load previous jobs."}
  }
  selectModel(m){
    this.model=m
    this.error=''
    this.job=this.history.get(m)
    if(!this.job) return
    const s=this.job.settings
    this.channels=s.channels
    this.t=s.t
    this.first=s.first
    this.last=s.last
    this.z=Math.min(this.last,Math.max(this.first,this.z))
    this.confidence=Math.round(s.confidence*100)
    this.area=Math.round(s.max_area*100)
    this.prompt=s.prompt
    this.threshold=s.threshold
  }
  async follow(job){
    try{
      while(true){
        this.job={...job,signature:this.keyFor(job.settings)}
        if(job.state==='done') this.history.set(job.model,this.job)
        if(!this.busy) break
        await new Promise(resolve=>setTimeout(resolve,2500))
        const response=await fetch(api+'/jobs/'+job.id)
        if(!response.ok) throw Error('Tracking failed')
        job=await response.json()
      }
    }catch{this.error='Connection lost. Refresh to reconnect to this run.'}
  }
  async run(){
    const model=this.model
    const body={...this.selection,model,prompt:this.prompt,
      threshold:this.threshold,max_area:this.area/100,confidence:this.confidence/100}
    this.job={state:'queued',message:'Starting…'}
    this.panel='Stack'
    this.row=50
    this.z=Math.min(this.last,Math.max(this.first,this.z))
    this.error=''
    try{
      const response=await fetch(api+'/jobs',post(body))
      const job=await response.json()
      if(!response.ok) throw Error(typeof job.detail==='string'?job.detail:'Check the volume settings.')
      await this.follow(job)
    } catch(e){this.job=null;this.error=e.message}
  }
  slider(key,title,min,max,step=1,offset=0,suffix=''){
    return html`<label>${title}<output>${this[key]+offset}${suffix}</output>
      <input type="range" ?disabled=${this.busy && ['t','confidence','area','threshold'].includes(key)} min=${min} max=${max} step=${step} .value=${String(this[key])}
        @input=${e=>this[key]=e.target.valueAsNumber}></label>`
  }
  grid(){
    return html`<div class="matrix">${this.a.colors.map((color,i)=>{
      const index=this.channels.indexOf(i)
      return html`<div class="channel" style="--accent:${colors[index]||'var(--line)'}">
        <button aria-pressed=${index>=0} @click=${()=>this.toggle(i)}
          ?disabled=${!this.busy && index<0 && this.channels.length===3}>
          ${this.plane({...this.region,channels:[i]},320)}
          <span>Ch ${i+1} <small>${color}</small><b>${index>=0?'✓':'+'}</b></span>
        </button>
        <input aria-label="Ch ${i+1} name" placeholder="Add label" maxlength="40" .value=${this.names[i]||''}
          @input=${e=>{this.names={...this.names,[i]:e.target.value};localStorage.setItem(this.key,JSON.stringify(this.names))}}>
      </div>`
    })}</div>
    <p class="note">Each channel is auto-contrasted separately. Compare structures, not brightness. Labels stay in this browser.</p>`
  }
  stack(){
    const r=this.region
    const row=Math.round((r.height-1)*this.row/100)
    const crop=new URLSearchParams({x:r.x,y:r.y,width:r.width,height:r.height})
    const aspect=(r.width*this.a.spacing[0])/((this.last-this.first+1)*this.a.spacing[2])
    const url=api+'/jobs/'+this.job?.id
    return html`<div class="stack">
      <div class="frame" @click=${e=>{
          const b=e.currentTarget.getBoundingClientRect()
          this.row=clamp((e.clientY-b.top)*100/b.height,100)
        }} style="aspect-ratio:${r.width}/${r.height};width:min(100%,${70*r.width/r.height}vh)">
        ${this.plane(r,1600)}
        ${this.match && this.z>=this.first && this.z<=this.last?html`<img class="overlay" style="opacity:${this.opacity/100}"
        src="/api/lif/jobs/${this.job.id}/overlay?z=${this.z-this.first}&${crop}" alt="Instance labels">`:nothing}
        ${this.match?html`<i class="rowline" style="top:${this.row}%"></i>`:nothing}
      </div></div>
      ${this.match?html`<div class="sideview">
        <small>XZ · Ch ${this.channels[0]+1} · Click the image above to move the section</small>
        <div class="depth" style="aspect-ratio:${aspect};width:min(100%,${aspect*210}px)">
          <img src="${url}/depth?z=${row}&${crop}" alt="XZ section">
          <img class="overlay" style="opacity:${this.opacity/100}" src="${url}/depth-labels?z=${row}&${crop}" alt="XZ labels">
        </div></div>`:nothing}
      <footer>${Math.floor(r.width/r.scale)} × ${Math.floor(r.height/r.scale)} px · Z ${this.z+1}
        <span>${(r.width*this.a.spacing[0]).toFixed(1)} µm wide</span></footer>
      ${this.match?this.slider('opacity','Label opacity',0,100,1,0,'%'):nothing}`
  }
  tools(){
    const a=this.a,r=this.region
    const job=this.job
    return html`<aside>
      <article><h2>View <small>Click to center</small></h2>
        <button class="map" aria-label="Recenter region" style="aspect-ratio:${a.width}/${a.height}"
          @click=${e=>{
            const box=e.currentTarget.getBoundingClientRect()
            this.cx=(e.clientX-box.left)*a.width/box.width
            this.cy=(e.clientY-box.top)*a.height/box.height
            if(!this.size){this.size=Math.min(512,a.width,a.height)}
          }}>
          ${this.plane({...r,x:0,y:0,width:a.width,height:a.height,scale:1},560)}
          <i style="left:${100*r.x/a.width}%;top:${100*r.y/a.height}%;width:${100*r.width/a.width}%;height:${100*r.height/a.height}%"></i>
        </button>
        <div class="pair"><select aria-label="Region size" @change=${e=>{
          this.size=+e.target.value
        }}>
        ${[128,256,512,1024,0].filter(s=>s<=Math.min(a.width,a.height)).map(s=>html`<option value=${s} ?selected=${this.size===s}>${s?s+' × '+s:'Whole field'}</option>`)}
        </select></div>
        <small>X ${r.x} · Y ${r.y} · ${(r.width*a.spacing[0]).toFixed(1)} µm wide</small>
        ${this.slider('gain','Display gain',0.5,3,0.1,0,'×')}
      </article>
      <article><h2>3D segmentation</h2>
        <div class="tabs">${['cellpose','sam'].map(m=>html`<button ?disabled=${this.busy} aria-pressed=${this.model===m}
          @click=${()=>{if(this.model!==m)this.selectModel(m)}}>${m==='sam'?'SAM 3.1':'Cellpose'}</button>`)}</div>
        ${this.model==='sam'?html`<p>256 px tiles · linked across Z</p>
          <input ?disabled=${this.busy} aria-label="SAM prompt" type="text" maxlength="120" .value=${this.prompt} @input=${e=>this.prompt=e.target.value}>
          ${this.slider('confidence','Confidence',5,95,1,0,'%')}
          ${this.slider('area','Max mask area per tile',1,100,1,0,'%')}`:html`<p>Cellpose-SAM v2 · 3D flows</p>
          ${this.slider('threshold','Cell probability threshold',-6,6,0.5)}`}
        <div class="pair">${['first','last'].map((key,i)=>html`<label>${i?'End Z':'Start Z'}
          <select ?disabled=${this.busy} .value=${String(this[key])} @change=${e=>this[key]=+e.target.value}>
          ${range(a.depth).map(n=>html`<option value=${n} ?selected=${this[key]===n}>${n+1}</option>`)}
          </select></label>`)}</div>
        <p class="scope">Whole field · ${a.width} × ${a.height} px at native resolution. Zoom only changes the view.</p>
        <button class="primary" ?disabled=${this.busy||this.first>=this.last||!a.spacing.every(Boolean)} @click=${this.run}>
        ${this.busy?'Analyzing…':'Segment whole field · '+(this.last-this.first+1)+' Z'}</button>
        <div aria-live="polite">
        ${this.error?html`<p role="alert">${this.error}</p>`:nothing}
        ${job?.state==='done'?html`<h3>${job.count} objects in field · ${job.seconds} s</h3>
          <p>${job.model==='sam'?'SAM 3.1':'Cellpose'} · ${this.match?'Last run':'Selection changed · overlay hidden'}</p>
          <div class="links">${['labels.ome.tif','objects.csv','settings.json'].map((s,i)=>html`<a download href="/api/lif/jobs/${job.id}/${s}">${['OME-TIFF','CSV','Settings'][i]}</a>`)}</div>`:
          html`<p>${job?.message}</p>
          ${this.busy && job.total?html`<progress value=${job.done} max=${job.total}></progress>
            <small>${Math.floor(100*job.done/job.total)}% complete · safe to refresh</small>`:nothing}`}
        </div>
      </article>
    </aside>`
  }
  render(){
    const a=this.a
    return html`<header><div class="logo"><img src="/static/icon.svg" width="23"></div>
      <h1>SAM Playground</h1><span class="chip">LIF</span>
      <div class="local">Local processing</div><a class="switch" href="/static/experiments.html">Experiments</a><a class="switch" href="?photo">Single image</a></header>
    ${!a?html`<p>Place a supported Leica .lif stack in data/ and refresh.</p>`:html`
      <main style="--gain:${this.gain}">
        <section class="bench">
          <div class="bar"><select aria-label="File and series" ?disabled=${this.busy} @change=${e=>{this.choose(this.files[+e.target.value]);this.restore()}}>
            ${this.files.map((f,i)=>html`<option value=${i} ?disabled=${!f.supported} ?selected=${f===a}>${f.file} · ${f.name}</option>`)}
          </select>
          <div class="tabs">${['Channels','Stack'].map(v=>html`<button aria-pressed=${this.panel===v} @click=${()=>this.panel=v}>${v}</button>`)}</div></div>
          <small>${a.width} × ${a.height} × ${a.depth} · ${a.colors.length} channels · ${a.dtype} · ${a.spacing.map(n=>n?.toFixed(3)||'?').join(' × ')} µm/voxel</small>
          <div class="picks">${this.channels.map((c,k)=>html`<button style="color:${colors[k]}" @click=${()=>this.toggle(c)}>Ch ${c+1} ${this.names[c]} ${this.channels.length>1?'×':''}</button>`)}
            <small>Choose up to 3 channels</small></div>
          ${this.slider('z','Z plane',0,a.depth-1,1,1,' / '+a.depth)}
          ${a.times>1?this.slider('t','Time',0,a.times-1,1,1,' / '+a.times):nothing}
          ${this.panel==='Channels'?this.grid():this.stack()}
        </section>
        ${this.tools()}
      </main>`}`
  }
}
customElements.define('lif-workspace',Workspace)
