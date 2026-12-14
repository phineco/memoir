const {chromium}=require('playwright');
const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,channel:process.env.UI_BROWSER_CHANNEL||'chrome'});
 try {
  const base=process.env.UI_TEST_URL;
  const c=await browser.newContext({viewport:{width:390,height:844}});
  await c.route('**/*',r=>new URL(r.request().url()).origin===base?r.continue():r.abort());
  const p=await c.newPage();p.setDefaultTimeout(5000);
  async function login(phone,password){await c.clearCookies();await c.request.post(base+'/login',{form:{phone,password}});}
  await login('ui-test','ui-test-only');
  async function measure(path,selector,max) {
   await p.goto(base+path);
   const box=await p.locator(selector).first().boundingBox();
   assert(box && box.y>=0 && box.y<=max,selector+' '+JSON.stringify(box));
   console.log(selector,box.y);
  }
  await measure('/f/ui?view=list','.person-card',540);
  await measure('/f/ui/tree/add','[name=spouse_id]',560);
  await measure('/f/ui/stories','.story-results .card',440);
  await measure('/f/ui/story/story','#articleBody',490);
  await measure('/f/ui/write','.ql-editor',420);
  await p.goto(base+'/f/empty');
  assert.equal(await p.locator('main a[href="/f/empty/write"]').count(),1);
  await login('ui-relative','ui-relative-test-only');
  await measure('/f/ui?view=list','.person-card',540);
  await p.goto(base+'/easy/listen?family_id=ui&page=2');
  await p.locator('.easy-story-link').first().click();
  await p.getByText('返回故事列表').click();
  assert.equal(new URL(p.url()).searchParams.get('page'),'2');
  const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64');
  await p.goto(base+'/f/ui/album/upload');
  await p.locator('[name=photo]').setInputFiles({name:'photo.png',mimeType:'image/png',buffer:png});
  await p.locator('[name=title]').fill('老院子合影');
  await p.locator('[name=location]').fill('老家');
  await p.locator('[name=time_precision]').selectOption('unknown');
  await p.locator('[name=person_id]').selectOption('grandma');
  await p.getByRole('button',{name:'保存到家庭相册'}).click();
  await p.waitForURL(/album\/[a-f0-9]{32}$/);
  await p.route('**/image*', r=>r.abort(),{times:1});
  await p.goto(base+'/easy/photos?family_id=ui&person=grandma');
  await p.getByText('重试加载').click();
  await p.locator('.photo-unavailable').waitFor({state:'detached'});
  await p.locator('.easy-photo-link').first().click();
  await p.getByText('返回家庭照片').click();
  assert.equal(new URL(p.url()).searchParams.get('person'),'grandma');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
