import './app.js'
import './lif.js'

const files = await fetch('/api/lif').then(r=>r.json()).catch(()=>[])
if (location.search === '?lif' || (files.length && location.search !== '?photo')) {
  const viewer = document.createElement('lif-workspace')
  viewer.files = files
  document.body.append(viewer)
} else {
  document.body.append(document.createElement('sam-playground'))
}
