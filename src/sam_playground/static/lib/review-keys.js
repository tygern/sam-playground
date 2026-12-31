import {html, nothing} from 'lit'

// The second review is embedded between other interactive dashboard sections.
export function bindReviewKeys(host, region, actions){
  function keydown(event){
    if(event.defaultPrevented || event.isComposing || event.metaKey || event.altKey || event.ctrlKey) return
    const key=event.key.toLowerCase()
    if(event.shiftKey && key!=='?') return
    const area=host.querySelector(region)
    if(!area) return
    const target=event.target
    if(target!==document.body && !host.contains(target)) return
    if(target.isContentEditable || target.closest('input, textarea, select, [role="textbox"]')) return
    const {top,bottom}=area.getBoundingClientRect()
    if(bottom<=0 || top>=innerHeight) return
    if(event.repeat && !key.startsWith('arrow')) return
    const command={
      arrowup:()=>host.z=Math.min((host.data.depth||9)-1,host.z+1),
      arrowdown:()=>host.z=Math.max(0,host.z-1),
      o:()=>host.hideOutlines=!host.hideOutlines,
      '?':()=>host.showKeys=!host.showKeys,
      escape:()=>host.showKeys=false,
      ...actions()
    }
    if(!Object.hasOwn(command,key)) return
    event.preventDefault()
    command[key]()
  }
  document.addEventListener('keydown',keydown)
  return ()=>document.removeEventListener('keydown',keydown)
}

export function shortcutBar(host,hints){
  return html`<div class="review-keys">
    <span><kbd>←</kbd> <kbd>→</kbd> Case</span>
    <span><kbd>↓</kbd> <kbd>↑</kbd> Z plane</span>
    <button aria-keyshortcuts="P" @click=${()=>host.resetZ()}><kbd>P</kbd> Reset Z</button>
    <button aria-keyshortcuts="O" @click=${()=>host.hideOutlines=!host.hideOutlines}><kbd>O</kbd> ${host.hideOutlines?'Show':'Hide'} outlines</button>
    <button aria-expanded=${!!host.showKeys} aria-keyshortcuts="?" @click=${()=>host.showKeys=!host.showKeys}><kbd>?</kbd> Shortcuts</button>
    ${host.showKeys?html`<div class="key-guide">
      ${hints.map(([key,label])=>html`<span><kbd>${key}</kbd> ${label}</span>`)}
      <span><kbd>0</kbd> Clear rating</span>
      <span><kbd>Esc</kbd> Close guide</span>
      <small>Shortcuts pause on sliders and form fields. Click an image to resume.</small>
    </div>`:nothing}
  </div>`
}
