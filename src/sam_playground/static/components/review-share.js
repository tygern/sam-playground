import {LitElement,html} from 'lit'
import {loadStudy,reviewerKey,snapshot} from '../lib/reviews.js'

class ReviewShare extends LitElement{
  static properties={message:{state:true}}
  createRenderRoot(){return this}
  async download(){
    const input=this.querySelector('input')
    if(!input.value.trim()){
      this.message='Enter a name or alias first.'
      input.focus()
      return
    }
    try{
      const file=snapshot(await loadStudy(),input.value)
      const a=document.createElement('a')
      a.href=URL.createObjectURL(new Blob([JSON.stringify(file)],{type:'application/json'}))
      a.download='reviews-'+file.reviewer.replace(/[^\p{L}\p{N}_-]+/gu,'-')+'.json'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),10000)
      this.message='Both rounds exported. Send the JSON file to the study organizer.'
    }catch(error){this.message=error.message}
  }
  render(){
    return html`<label>Reviewer <input type="text" maxlength="60" placeholder="Name or alias"
      .value=${localStorage.getItem(reviewerKey)||''}
      @input=${e=>{localStorage.setItem(reviewerKey,e.target.value);this.message=''}}></label>
      <button @click=${this.download}>Export all reviews ↓</button>
      <a href="consensus.html">Import &amp; consensus ↗</a>
      <small role="status">${this.message||'One reviewer per browser profile. Includes both rounds.'}</small>`
  }
}
customElements.define('review-share',ReviewShare)
