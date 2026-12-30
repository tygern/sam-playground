import {LitElement, html, nothing} from 'lit'

const paths = {
  upload:'M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6',
  save:'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',
  scan:'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5M3 12h18',
  image:'M3 4h18v16H3zM3 16l6-6 5 5 3-3 4 4M16 8h1',
  box:'M4 4h16v16H4z',
  layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
}
const icon = name => html`<svg aria-hidden="true" viewBox="0 0 24 24"><path d=${paths[name]}/></svg>`
const palette = ['#61eac0','#ffad68','#a799ff','#ff789b','#63c8ff','#fae379']
const pct = n => Math.round(n*100) + '%'

class MaskRow extends LitElement {
  static properties = {item:{attribute:false}, index:{type:Number}, label:{}, area:{type:Number}}
  createRenderRoot(){return this}
  render(){
    const {item,index,label,area} = this
    return html`<button class="object" aria-pressed=${!item.hidden} @click=${()=>this.dispatchEvent(new Event('toggle-mask'))}>
      <i style="background:${item.color}"></i><span>${label} · ${index+1}
      <small>${(100*item.pixels/area).toFixed(1)}% of image</small></span>
      <b>${pct(item.score)}</b></button>`
  }
}
customElements.define('mask-row',MaskRow)

async function decode(src){
  const img = new Image()
  img.src = src
  await img.decode()
  return img
}

async function prepare(item,index){
  const img = await decode('data:image/png;base64,'+item.mask)
  const layer = document.createElement('canvas')
  layer.width = img.width
  layer.height = img.height
  const ctx = layer.getContext('2d')
  ctx.drawImage(img,0,0)
  const pixels = ctx.getImageData(0,0,img.width,img.height)
  for(let i=0;i<pixels.data.length;i+=4) pixels.data[i+3] = pixels.data[i]
  ctx.putImageData(pixels,0,0)
  ctx.globalCompositeOperation = 'source-in'
  ctx.fillStyle = item.color = palette[index%palette.length]
  ctx.fillRect(0,0,img.width,img.height)
  item.layer = layer
}

class Playground extends LitElement {
  static properties = Object.fromEntries(
    ['file','busy','prompt','confidence','opacity','boxes','result','error','original','drag'].map(k=>[k,{state:true}])
  )
  createRenderRoot(){return this}
  constructor(){
    super()
    this.confidence = 40
    this.opacity = 38
    this.boxes = true
    this.prompt = 'person'
  }
  async firstUpdated(){
    this.canvas = this.querySelector('canvas')
    this.paste = e => this.open(e.clipboardData.files[0])
    window.addEventListener('paste',this.paste)
    try {
      const blob = await (await fetch('/static/astronaut.png')).blob()
      if(!this.file && !this.loading) await this.open(new File([blob],'astronaut.png',{type:blob.type}),true)
    } catch {this.error = 'Sample unavailable. Open an image to begin.'}
  }
  disconnectedCallback(){
    window.removeEventListener('paste',this.paste)
    super.disconnectedCallback()
  }
  async open(file,sample=false){
    if(!file) return
    const token = this.loading = Symbol()
    const url = URL.createObjectURL(file)
    try {
      this.error = ''
      if(!['image/jpeg','image/png','image/webp'].includes(file.type)) throw Error('Choose a JPEG, PNG or WebP image.')
      if(file.size>20*1024*1024) throw Error('Choose a file up to 20 MB.')
      const img = await decode(url)
      if(token!==this.loading) return
      if(img.width*img.height>25000000) throw Error('Choose an image up to 25 megapixels.')
      this.file = file
      this.img = img
      this.result = null
      this.original = false
      this.busy = false
      this.canvas.width = img.width
      this.canvas.height = img.height
      this.draw()
      if(sample) this.run()
      else {
        this.prompt = ''
        this.querySelector('input[type=text]').focus()
      }
    } catch(e){this.error=e.message}
    finally {URL.revokeObjectURL(url)}
  }
  async run(){
    if(this.busy || !this.file || !this.prompt.trim()) return
    const file = this.file
    this.busy = true
    this.error = ''
    this.result = null
    this.original = false
    this.draw()
    const data = new FormData()
    data.append('image',file)
    data.append('prompt',this.prompt.trim())
    data.append('confidence',this.confidence/100)
    try {
      const response = await fetch('/api/segment',{method:'POST',body:data})
      const result = await response.json()
      if(!response.ok) throw Error(typeof result.detail==='string'?result.detail:'Check the image and prompt.')
      if(this.file!==file) return
      await Promise.all(result.objects.map(prepare))
      if(this.file!==file) return
      this.result = result
      this.draw()
    } catch(e){if(this.file===file) this.error=e.message}
    finally {if(this.file===file) this.busy=false}
  }
  draw(){
    if(!this.img) return
    const {width:w,height:h} = this.canvas
    const c = this.canvas.getContext('2d')
    c.clearRect(0,0,w,h)
    c.drawImage(this.img,0,0)
    if(!this.result || this.original) return
    const {objects,width,height} = this.result
    c.save()
    c.scale(w/width,h/height)
    c.lineWidth = Math.max(width,height)/350
    for(const item of objects){
      if(item.hidden) continue
      c.globalAlpha = this.opacity/100
      c.drawImage(item.layer,0,0)
      c.globalAlpha = 1
      if(this.boxes){
        const [x,y,r,b] = item.box
        c.strokeStyle = item.color
        c.strokeRect(x,y,r-x,b-y)
      }
    }
    c.restore()
  }
  save(mask){
    const a = document.createElement('a')
    a.download = this.file.name.replace(/\.[^.]+$/,'')+(mask?'-mask.png':'-overlay.png')
    let canvas = this.canvas
    if(mask){
      canvas = document.createElement('canvas')
      canvas.width = this.canvas.width
      canvas.height = this.canvas.height
      const c = canvas.getContext('2d')
      c.imageSmoothingEnabled = false
      for(const o of this.result.objects) if(!o.hidden) c.drawImage(o.layer,0,0,canvas.width,canvas.height)
      c.globalCompositeOperation = 'source-in'
      c.fillStyle = 'white'
      c.fillRect(0,0,canvas.width,canvas.height)
      c.globalCompositeOperation = 'destination-over'
      c.fillStyle = 'black'
      c.fillRect(0,0,canvas.width,canvas.height)
    }
    canvas.toBlob(blob=>{
      a.href = URL.createObjectURL(blob)
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),5000)
    })
  }
  slider(key,title,min,max){
    return html`<label>${title}<output>${this[key]}%</output>
      <input type="range" min=${min} max=${max} .value=${String(this[key])}
      @input=${e=>{this[key]=e.target.valueAsNumber;this.draw()}}></label>`
  }
  render(){
    const r = this.result
    const visible = r?.objects.some(o=>!o.hidden)
    return html`
    <header><div class="logo">${icon('scan')}</div><h1>SAM Playground</h1>
      <span class="chip">3.1</span><div class="local">Local · MLX</div><a class="switch" href="?lif">LIF stacks</a>
      <input hidden type="file" accept="image/jpeg,image/png,image/webp"
        @change=${e=>{this.open(e.target.files[0]);e.target.value=''}}>
      <button @click=${()=>this.querySelector('input[type=file]').click()}>${icon('upload')} Open image</button>
    </header>
    <main>
      <section class="viewer">
        <div class="bar">${icon('image')}<span>${this.file?.name}</span>
          <button ?disabled=${!r} aria-pressed=${!!this.original} @click=${()=>{this.original=!this.original;this.draw()}}>
            ${this.original?'Show overlay':'Show original'}</button></div>
        <div class="stage ${this.drag?'drag':''}" @dragover=${e=>{e.preventDefault();this.drag=true}}
          @dragleave=${()=>this.drag=false} @drop=${e=>{e.preventDefault();this.drag=false;this.open(e.dataTransfer.files[0])}}>
          <canvas></canvas>
        </div>
        <footer><span>${this.img?this.img.width+' × '+this.img.height+' px':''}</span>Drop or paste an image</footer>
      </section>
      <aside>
        <form @submit=${e=>{e.preventDefault();this.run()}}>
          <h2>Segmentation</h2>
          <label>Object prompt<input type="text" placeholder="e.g. red car" maxlength="120" .value=${this.prompt}
            ?disabled=${this.busy} @input=${e=>this.prompt=e.target.value}></label>
          ${this.slider('confidence','Minimum confidence',5,95)}
          <button class="primary" ?disabled=${!this.file || !this.prompt.trim() || this.busy}>
            ${icon('scan')}${this.busy?'Analyzing…':'Run segmentation'}</button>
        </form>
        <article aria-live="polite">
          <h2>Objects <span class="chip">${r?.objects.length??'–'}</span><small>${r?r.seconds+' s':''}</small></h2>
          ${this.error?html`<p role="alert">${this.error}</p>`:this.busy?html`<p>Running SAM 3.1 locally…</p>`:
          !r?html`<p>Enter a short description of what to find.</p>`:!r.objects.length?html`<p>No matches. Lower the confidence or try another prompt.</p>`:
          html`<div class="results">${r.objects.map((o,i)=>html`<mask-row .item=${o} .index=${i} .label=${r.prompt} .area=${r.width*r.height}
            @toggle-mask=${e=>{o.hidden=!o.hidden;e.target.requestUpdate();this.requestUpdate();this.draw()}}></mask-row>`)}</div>`}
        </article>
        <article>
          <h2>Overlay</h2>
          ${this.slider('opacity','Mask opacity',0,100)}
          <label class="check">${icon('box')}Bounding boxes<input type="checkbox" .checked=${this.boxes}
            @change=${e=>{this.boxes=e.target.checked;this.draw()}}></label>
          <div class="downloads"><button ?disabled=${!visible || this.original} @click=${()=>this.save(false)}>${icon('save')}Overlay</button>
          <button ?disabled=${!visible} @click=${()=>this.save(true)}>${icon('save')}Mask</button></div>
        </article>
      </aside>
    </main>`
  }
}
customElements.define('sam-playground',Playground)
