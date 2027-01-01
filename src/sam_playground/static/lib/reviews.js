export const ratings=['Correct','Merged','Split','Missed','False detection','Boundary error','Ambiguous']
export const reviewerKey='sam:reviewer'
export const identity=name=>name.trim().normalize().toLowerCase()

async function read(path){
  const response=await fetch('/api/experiments/'+path+'.json',{cache:'no-store'})
  if(!response.ok)throw Error('Open a study with both review rounds installed.')
  return response.json()
}

export async function loadStudy(){
  const [first,second,progress]=await Promise.all([
    read('review/index'),read('round2/cases/index'),read('round2/progress')
  ])
  const rounds=[first.batch,progress.batch]
  const bytes=new TextEncoder().encode(JSON.stringify([rounds,first,second]))
  const hash=await crypto.subtle.digest('SHA-256',bytes)
  const id=Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('')
  const items=[]
  for(const group of first.groups){
    group.samples.forEach((s,i)=>items.push({
      round:1,key:group.trial+'-'+s.label,method:group.trial,number:i+1,
      options:['Cellpose',group.trial,'Neither','Unsure']
    }))
  }
  second.cases.forEach((c,i)=>{
    for(const method of second.methods)items.push({
      round:2,key:i+'/'+method,method,number:i+1,holdout:c.holdout,options:ratings
    })
  })
  return {id,items,keys:['review:'+first.batch,progress.batch+':ratings']}
}

export function validate(file,study){
  if(file?.format!=='sam-reviews/1'||typeof file.reviewer!=='string'||
     !file.reviewer.trim()||file.reviewer.length>60||!Array.isArray(file.votes)||file.votes.length!==2)
    throw Error('Expected a file from Export all reviews.')
  if(file.study!==study.id)throw Error('Study or review cases do not match.')
  let count=0
  for(const [i,votes] of file.votes.entries()){
    if(!votes||typeof votes!=='object'||Array.isArray(votes))throw Error('Invalid review data.')
    const allowed=new Map(study.items.filter(item=>item.round===i+1).map(item=>[item.key,item.options]))
    for(const [key,value] of Object.entries(votes)){
      if(!allowed.get(key)?.includes(value))throw Error('Unknown case, method or rating.')
      count++
    }
  }
  if(!count)throw Error('Score at least one case before exporting.')
  return {format:file.format,study:study.id,reviewer:file.reviewer.trim(),votes:file.votes}
}

export function snapshot(study,reviewer){
  const votes=study.keys.map(key=>JSON.parse(localStorage.getItem(key)||'{}'))
  return validate({format:'sam-reviews/1',study:study.id,reviewer,votes},study)
}

// Compare only judgments on the same case and method. Missing ratings abstain.
export function summarize(study,files,holdout){
  const groups=new Map(),conflicts=[]
  let shared=0
  for(const item of study.items){
    if(item.round===2&&item.holdout!==holdout)continue
    const id=item.round+'/'+item.method
    if(!groups.has(id))groups.set(id,{...item,counts:item.options.map(()=>0),total:0})
    const group=groups.get(id),answers=[]
    for(const file of files){
      const value=file.votes[item.round-1][item.key]
      if(!value)continue
      group.counts[item.options.indexOf(value)]++
      group.total++
      answers.push([file.reviewer,value])
    }
    if(answers.length>=2){
      shared++
      if(new Set(answers.map(a=>a[1])).size>1)conflicts.push({...item,answers})
    }
  }
  return {groups:[...groups.values()].filter(g=>g.total),shared,conflicts}
}
