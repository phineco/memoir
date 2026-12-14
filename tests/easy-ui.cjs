const {chromium}=require('playwright');const assert=require('node:assert/strict');
(async()=>{
 const browser=await chromium.launch({headless:true,channel:process.env.UI_BROWSER_CHANNEL||'chrome'});
 try{
  const context=await browser.newContext();const base=process.env.UI_TEST_URL;
  await context.request.post(base+'/login',{form:{phone:'ui-test',password:'ui-test-only'}});
  const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await page.addInitScript(()=>{
   window.__spoken=[];
   window.SpeechSynthesisUtterance=class{constructor(text){this.text=text}};
   Object.defineProperty(window,'speechSynthesis',{value:{speak(u){window.__spoken.push(u.text)},cancel(){}}});
  });
  await page.goto(base+'/easy?family_id=ui');assert.equal(await page.evaluate(()=>getComputedStyle(document.body).fontSize),'22px');
  const paths=['/easy?family_id=ui','/easy/records','/easy/listen','/easy/settings','/easy/help','/easy/photos','/easy/f/ui/story/story','/easy/f/ui/interview/new'];let layouts=0;
  for(const width of [320,375,390,430,768,1280,1440]){
   await page.setViewportSize({width,height:900});
   for(const path of paths){
    assert.equal((await page.goto(base+path)).status(),200,path);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth+1),`${width} ${path} overflow`);
    const tiny=await page.locator('.btn-primary,.btn-secondary,.btn-danger,.btn-small,button,summary,.easy-nav a').evaluateAll(ns=>ns.filter(n=>n.checkVisibility()).filter(n=>{const r=n.getBoundingClientRect();return r.height<55||r.width<55}).map(n=>n.textContent));
    assert.deepEqual(tiny,[],`${width} ${path} tiny targets`);layouts++;
   }
  }
  await page.setViewportSize({width:390,height:844});await page.goto(base+'/easy/settings');
  assert(await page.locator('[name=theme][value=contrast]').isHidden());
  await page.getByText('更多显示设置',{exact:true}).click();
  await page.locator('[name=theme][value=contrast]').check();
  await page.getByRole('link',{name:'使用帮助'}).click();
  assert.equal(await page.locator('html').getAttribute('data-theme'),'contrast');
  await page.locator('#helpReadBtn').click();
  assert.match(await page.evaluate(()=>window.__spoken[0]),/讲故事/);
  await page.locator('#helpReadBtn').click();
  await page.getByRole('link',{name:'设置',exact:true}).click();
  await page.locator('[data-display-setting][name=size][value="26"]').check();
  for (const [width,height] of [[320,640],[390,844],[430,900]]) {
   await page.setViewportSize({width,height});
   await page.goto(base+'/easy');
   const tasks=page.locator('.easy-home .easy-task');
   assert.equal(await tasks.count(),4);
   assert(await tasks.evaluateAll(items=>items.every(item=>{
    const r=item.getBoundingClientRect();
    return r.top>=0 && r.bottom<=innerHeight && r.height>=64 && r.right<=innerWidth;
   })), 'All tasks fit at '+width);
  }
  await page.getByRole('link',{name:'听故事',exact:true}).click();
  await page.getByRole('link',{name:/奶奶的老院子/}).click();
  assert(await page.locator('#storyReadBtn').isVisible());
  await page.locator('#storyReadBtn').click();
  assert.match(await page.evaluate(()=>window.__spoken[0]),/夏天的傍晚/);
  await page.locator('#storyReadBtn').click();
  assert(await page.locator('[data-reading-size="22"]').isHidden());
  await page.getByText('调整字号',{exact:true}).click();
  assert(await page.locator('[data-reading-size="22"]').isVisible());
  await page.getByRole('link',{name:'回首页'}).click();
  await page.getByRole('link',{name:'选话题或陪家人讲'}).click();
  assert(await page.locator('[name=recording_mode]').isVisible());
  await page.getByRole('link',{name:'回首页'}).click();
  await page.getByRole('button',{name:'讲故事',exact:true}).click();
  assert(await page.locator('#interview-question').isVisible());
  assert.equal(await page.locator('#recording-consent').isChecked(),false);
  const active=page.url();
  await page.getByRole('link',{name:'回首页'}).click();
  await page.getByRole('link',{name:'继续上次讲述'}).click();
  assert.equal(page.url(),active);
  await page.goto(base+'/easy/f/ui/story/story');assert.equal(await page.locator('#articleBody').evaluate(n=>getComputedStyle(n).fontSize),'26px');
  await page.setViewportSize({width:320,height:900});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
  await page.goto(base+'/easy/f/ui/interview/new');await page.getByRole('button',{name:'开始这一段'}).click();assert(page.url().includes('/easy/f/ui/interview/'));
  await page.getByText('改用文字回答',{exact:true}).click();
  await page.locator('#interview-answer-form [name=answer]').fill('小时候我和家人在老院子乘凉。');await page.getByRole('button',{name:'保存回答，下一题'}).click();assert(page.url().includes('/easy/'));
  await page.getByRole('button',{name:'先休息，稍后继续'}).click();await page.goto(base+'/easy');assert(await page.getByRole('button',{name:'继续上次讲述'}).isVisible());
  await page.setViewportSize({width:390,height:844});await page.screenshot({path:'/private/tmp/memoir-easy-home.png',fullPage:true});
  await page.getByRole('button',{name:'继续上次讲述'}).click();
  assert(await page.locator('#record-start').isVisible());
  await page.getByRole('button',{name:'结束本段，去整理'}).click();assert(page.url().includes('/easy/f/ui/organize/'));
  await page.getByRole('button',{name:'用当前原稿人工整理（不调用 AI）'}).click();await page.locator('[name=body]').fill('我核对过的故事。');
  assert(await page.locator('[data-preview-confirm] button[type=submit]').isDisabled());
  await page.getByRole('button',{name:'暂存核对结果'}).click();
  await page.locator('[name=confirm_review]').check();await page.getByRole('button',{name:'保存为我的故事草稿'}).click();assert(page.url().includes('/easy/f/ui/organize/'));
  assert(await page.getByRole('heading',{name:'草稿已保存'}).isVisible());
  await page.getByRole('link',{name:'回到我的记录'}).click();
  assert(page.url().includes('/easy/records'));
  assert.deepEqual(errors,[]);console.log(`Easy interview -> draft flow + ${layouts} layouts and large font passed`);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
