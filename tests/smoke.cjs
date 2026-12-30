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
    assert.deepEqual(errors,[])
  } finally {
    await browser.close()
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
