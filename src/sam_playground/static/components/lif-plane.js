import {LitElement,html} from 'lit'
import {api,post} from '../lib/lif.js'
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

