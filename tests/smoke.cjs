// Optional browser check. Intercept inference to keep CI independent of model weights.
const {chromium} = require('playwright')
const assert = require('node:assert/strict')

async function run() {
  const browser = await chromium.launch(process.env.CHROME_CHANNEL ? {channel:process.env.CHROME_CHANNEL} : {})
  try {
    const page = await browser.newPage({baseURL:process.env.BASE_URL || 'http://127.0.0.1:18013'})
    const errors = []
    page.on('pageerror', e => errors.push(e.message))
    page.setDefaultTimeout(6000)
    await page.route('**/api/segment', r => r.fulfill({json:{
      width:512,height:512,objects:[],prompt:'person',seconds:0.1
    }}))
    for (const width of [1280,375]) {
      await page.setViewportSize({width,height:800})
      await page.goto('/?photo')
      await page.waitForFunction(() => document.querySelector('sam-playground')?.result)
      await page.goto('/?lif')
      await page.waitForSelector('lif-workspace header')
      await page.goto('/static/methods.html#H1')
      assert.equal(await page.locator('div:target dt').innerText(),'H1')
      assert.equal(await page.locator('dl>div').count(),52)
      assert.ok(await page.evaluate(()=>document.body.scrollWidth<=innerWidth))
    }
    await reviewShortcuts(page)
    await reviewExchange(page)
    assert.deepEqual(errors,[])
  } finally {
    await browser.close()
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})

async function reviewShortcuts(page) {
  const sample = {label:1,x:20,y:30,z:1,voxels:90,planes:3,contrast:8}
  const group = {trial:'CP11',title:'Test',question:'Which mask?',kind:'lost',
    total:2,one:0,end:0,samples:[sample,{...sample,label:2}]}
  await page.route('**/api/experiments/review/index.json', r => r.fulfill({
    json:{batch:'test',depth:3,groups:[group]}
  }))
  await page.route('**/api/experiments/**/*.png', r => r.fulfill({
    path:'src/sam_playground/static/astronaut.png'
  }))
  const press = key => page.keyboard.press(key)
  await page.setViewportSize({width:1280,height:900})
  await page.goto('/static/review.html?case=1')
  await page.waitForSelector('.views')
  await press('2')
  assert.match(await page.locator('.vote [aria-pressed=true]').innerText(),/CP11/)
  await press('n')
  assert.match(page.url(),/case=2$/)
  await press('ArrowLeft')
  await press('0')
  assert.equal(await page.locator('.vote [aria-pressed=true]').count(),0)
  await press('ArrowUp')
  await press('ArrowUp')
  const z = page.locator('.adjust input').first()
  assert.equal(await z.inputValue(),'2')
  await press('p')
  assert.equal(await z.inputValue(),'1')
  await z.focus()
  await press('ArrowRight')
  assert.match(page.url(),/case=1$/)
  await page.locator('.slice').first().click()
  await press('?')
  await page.waitForSelector('.key-guide')
  await press('Escape')
  assert.equal(await page.locator('.key-guide').count(),0)

  // Mount the embedded review without needing a prior experiment batch.
  await page.route('**/api/experiments/round2/cases/index.json', r => r.fulfill({
    json:{depth:3,methods:['H8'],cases:[1,2].map(z=>({z,x:10,y:20,holdout:false}))}
  }))
  await page.evaluate(async()=>{
    document.body.replaceChildren()
    await import('/static/components/round2-cases.js')
    const review=document.createElement('round-cases')
    review.setAttribute('batch','test')
    document.body.append(review)
  })
  await page.waitForSelector('.crops')
  await press('s')
  await press('3')
  const view = page.getByLabel('Rate View 2')
  assert.equal(await view.inputValue(),'Split')
  await press('ArrowRight')
  assert.equal(await view.inputValue(),'')
  await press('ArrowLeft')
  assert.equal(await view.inputValue(),'Split')
  await press('0')
  assert.equal(await view.inputValue(),'')
}

async function reviewExchange(page){
  const fs=require('node:fs/promises')
  await page.route('**/api/experiments/round2/progress.json',r=>r.fulfill({json:{batch:'test'}}))
  await page.route('**/api/experiments/round2/cases/index.json',r=>r.fulfill({json:{
    methods:['Cellpose','CP07','D4','H8'],cases:[{holdout:false},{holdout:true}]
  }}))
  await page.goto('/static/review.html?case=1')
  await page.locator('review-share input').fill('Ada')
  await page.locator('.vote button').first().click()
  await page.evaluate(()=>localStorage.setItem('test:ratings',JSON.stringify({'0/H8':'Correct','1/H8':'Merged'})))
  const download=page.waitForEvent('download')
  await page.locator('review-share button').click()
  const ada=JSON.parse(await fs.readFile(await (await download).path(),'utf8'))
  assert.equal(ada.reviewer,'Ada')
  assert.equal(ada.votes[0]['CP11-1'],'Cellpose')
  assert.equal(ada.votes[1]['1/H8'],'Merged')
  const ben={...ada,reviewer:'Ben',votes:[{'CP11-1':'Neither'},{'0/H8':'Split','1/H8':'Merged'}]}
  await page.goto('/static/consensus.html')
  const upload=async(...files)=>{
    await page.locator('input[type=file]').setInputFiles(files.map((f,i)=>({
      name:i+'.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(f))
    })))
  }
  await upload(ada,ben,ada,{...ada,study:'wrong'},{...ada,votes:[{bad:'Unsure'},{}]})
  await page.getByText(/Unknown case/).waitFor()
  assert.match(await page.locator('[role=status]').innerText(),/Already imported.*do not match/s)
  await page.reload()
  await page.getByText('Reviewer progress · 2').waitFor()
  assert.equal(await page.locator('.conflict').count(),2)
  assert.match(await page.locator('table').last().innerText(),/50%/)
  await page.locator('input[type=checkbox]').check()
  assert.equal(await page.locator('.conflict').count(),1)
  page.once('dialog',d=>d.accept())
  await upload({...ada,reviewer:'BEN'})
  await page.getByText('Cases to revisit · 0').waitFor()
  assert.equal(await page.locator('table').first().locator('tbody tr').count(),2)
  assert.deepEqual(await page.evaluate(()=>JSON.parse(localStorage.getItem('test:ratings'))),ada.votes[1])
}
