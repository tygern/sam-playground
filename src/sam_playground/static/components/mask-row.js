import {LitElement,html} from 'lit'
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

