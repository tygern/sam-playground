import {LitElement,html,nothing} from 'lit'
import {identity,loadStudy,ratings,summarize,validate} from '../lib/reviews.js'

class ReviewConsensus extends LitElement{
  static properties={study:{state:true},files:{state:true},messages:{state:true},holdout:{state:true},error:{state:true},busy:{state:true}}
  createRenderRoot(){return this}
  async connectedCallback(){
    super.connectedCallback()
    this.holdout=false
    this.messages=[]
    try{
      const study=await loadStudy()
      this.key='sam:consensus:'+study.id
      this.files=JSON.parse(localStorage.getItem(this.key)||'[]').map(f=>validate(f,study))
      this.study=study
    }catch(e){this.error=e.message}
  }
  save(files){
    localStorage.setItem(this.key,JSON.stringify(files))
    this.files=files
  }
  async add(list){
    if(this.busy)return
    this.busy=true
    const messages=[]
    for(const file of Array.from(list)){
      try{
        if(file.size>2**20)throw Error('File exceeds 1 MB.')
        const incoming=validate(JSON.parse(await file.text()),this.study)
        const old=this.files.find(f=>identity(f.reviewer)===identity(incoming.reviewer))
        if(old){
          if(JSON.stringify(old.votes)===JSON.stringify(incoming.votes)){
            messages.push(file.name+' · Already imported')
            continue
          }
          if(!confirm('Replace both rounds for '+old.reviewer+'? This will also remove any ratings missing from the new file.')){
            messages.push(file.name+' · Kept previous ratings')
            continue
          }
        }
        this.save([...this.files.filter(f=>f!==old),incoming])
        messages.push(file.name+' · Imported')
      }catch(e){messages.push(file.name+' · '+(e instanceof SyntaxError?'Invalid JSON':e.message))}
    }
    this.messages=messages
    this.busy=false
  }
  remove(file){
    if(confirm('Remove '+file.reviewer+' from this dashboard?')){
      this.save(this.files.filter(f=>f!==file))
      this.messages=[]
    }
  }
  progress(){
    const sets=[undefined,false,true].map(value=>this.study.items.filter(i=>i.holdout===value))
    return html`<section><h2>Reviewer progress · ${this.files.length}</h2>
      <p>Cases with at least one judgment. A Round 2 case can include several methods.</p>
      <div class="scroll"><table><thead><tr><th>Reviewer</th><th>Round 1</th><th>Round 2</th><th>Holdout</th><th>All judgments</th><th></th></tr></thead>
      <tbody>${this.files.map(f=>html`<tr><td>${f.reviewer}</td>
        ${sets.map(items=>{
          const voted=items.filter(i=>f.votes[i.round-1][i.key])
          const count=list=>new Set(list.map(i=>i.round===1?i.key:i.number)).size
          return html`<td>${count(voted)} / ${count(items)}</td>`
        })}
        <td>${f.votes.reduce((n,v)=>n+Object.keys(v).length,0)}</td>
        <td><button @click=${()=>this.remove(f)}>Remove</button></td></tr>`)}</tbody></table></div></section>`
  }
  scores(groups,round){
    const rows=groups.filter(g=>g.round===round)
    const titles=round===1?['Cellpose','Candidate','Neither','Unsure']:ratings
    if(!rows.length)return html`<p>No ratings for this set.</p>`
    return html`<div class="scroll"><table><thead><tr><th>${round===1?'Candidate':'Method'}</th><th>Votes</th>
      ${titles.map(t=>html`<th>${t}</th>`)}${round===2?html`<th>Correct %</th>`:nothing}</tr></thead>
      <tbody>${rows.map(g=>html`<tr><td>${g.method}</td><td>${g.total}</td>
       ${g.counts.map(n=>html`<td>${n}</td>`)}
       ${round===2?html`<td><b>${Math.round(100*g.counts[0]/g.total)}%</b></td>`:nothing}</tr>`)}</tbody></table></div>`
  }
  results(){
    const {groups,shared,conflicts}=summarize(this.study,this.files,this.holdout)
    return html`${this.progress()}
      <section><h2>Round 1 · Pairwise choices</h2>${this.scores(groups,1)}
        <h2>Round 2 · Method ratings</h2>
        <label><input type="checkbox" .checked=${this.holdout} @change=${e=>this.holdout=e.target.checked}> Use holdout cases only for Round 2</label>
        ${this.scores(groups,2)}
        <p>Each rating counts once. Correct % includes ambiguous ratings in the denominator. Methods may have different samples. These judgments on selected examples do not measure overall accuracy.</p></section>
      <section><h2>Cases to revisit · ${conflicts.length}</h2>
        <p>${shared?shared-conflicts.length+' of '+shared+' shared comparisons had unanimous ratings.':'No overlapping ratings yet. Import another reviewer who scored the same cases.'}
        Includes Round 1 and the selected Round 2 set. Only comparisons with at least two reviewers count.</p>
        ${conflicts.map(c=>{
          const href=c.round===1?'review.html?trial='+encodeURIComponent(c.method):'round2.html?method='+encodeURIComponent(c.method)
          return html`<div class="conflict"><a href=${href+'&case='+c.number}>Round ${c.round} · ${c.method} · Case ${c.number} ↗</a>
          ${c.answers.map(([name,value])=>html`<span>${name} · <strong>${value}</strong></span>`)}</div>`
        })}</section>`
  }
  render(){
    return html`<header><img src="icon.svg" width="32" alt=""><h1>Review consensus</h1>
      <nav><a class="switch" href="review.html">Round 1</a><a class="switch" href="round2.html">Round 2</a></nav></header>
      ${!this.study?html`<p>${this.error||'Loading study…'}</p>`:html`
      <section @dragover=${e=>e.preventDefault()} @drop=${e=>{e.preventDefault();this.add(e.dataTransfer.files)}}>
        <h2>Import reviews <span class="chip">Study ${this.study.id.slice(0,10)}</span></h2>
        <p>Drop JSON files from Export all reviews here, including your own to count your votes. This dashboard reveals method names.</p>
        <label class="picker">Choose review files <input type="file" accept=".json" multiple ?disabled=${this.busy}
          @change=${e=>{this.add(e.target.files);e.target.value=''}}></label>
        <p>One submission per name. Imports stay in this browser, separate from your personal ratings. Keep the original files.</p>
        <div role="status">${this.messages.map(m=>html`<p>${m}</p>`)}</div>
      </section>
      ${this.files.length?this.results():nothing}`}`
  }
}
customElements.define('review-consensus',ReviewConsensus)
