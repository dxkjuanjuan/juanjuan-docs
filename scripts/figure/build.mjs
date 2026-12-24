// Read the validated UTF-8 data passed by figures.py. No file paths from the spec.
import {readFileSync} from 'node:fs'
import {createRequire} from 'node:module'
import {render} from './render.mjs'

async function image(html) {
  const {chromium}=createRequire(import.meta.url)('playwright')
  const browser=await chromium.launch({headless:true,chromiumSandbox:true,
    executablePath:process.env.TEACHING_BROWSER||undefined})
  try{
    const page=await browser.newPage({viewport:{width:1100,height:1150},deviceScaleFactor:3,
      reducedMotion:'reduce',javaScriptEnabled:false,offline:true})
    await page.route('**/*',route=>route.abort())
    await page.setContent(html,{waitUntil:'load'})
    return (await page.locator('svg.jf-object').screenshot({animations:'disabled'})).toString('base64')
  }finally{await browser.close()}
}

try {
  const spec=JSON.parse(readFileSync(0,'utf8'))
  const out=render(spec,{dark:process.argv.includes('--dark')})
  if(process.argv.includes('--word')) out.png=await image(out.html)
  process.stdout.write(JSON.stringify(out))
}catch(error){
  console.error(error.message)
  process.exitCode=1
}
