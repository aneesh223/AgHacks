// Run with playwright-cli -s=bitecount-qa run-code --filename=tools/qa/simulation-browser.js
// Screenshots go in the command working directory; use a test-owned temporary directory.
// Base URL: the origin the session is already on (playwright-cli goto
// http://host:port/ first to test another server), else http://127.0.0.1:8000.
async page => {
 const base=/^https?:/.test(page.url())?new URL(page.url()).origin:'http://127.0.0.1:8000';
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.setViewportSize({width:1440,height:960});
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.goto(base+'/sim/');
 // Expected coverage text comes from the served replay, never a literal,
 // so regenerating replays cannot strand this check (same rounding as sim-core calibration).
 const rep=await (await page.request.get(base+'/sim/assets/replays.json')).json();
 const pct=id=>`${+(rep.scenarios.find(s=>s.id===id).metrics.quarantine.coverage_95*100).toFixed(1)}%`;
 await page.locator('#calCoverage').filter({hasText:pct('gps_denial')}).waitFor();
 const scenarios=[];
 for(const value of ['healthy','gps_denial','wheel_slip','imu_drift','combined']){
  await page.getByRole('combobox',{name:'Scenario',exact:true}).selectOption(value);
  const coverage=await page.locator('#calCoverage').innerText();
  if(!coverage.includes(pct(value)))throw Error(`Coverage for ${value}: page ${coverage}, replay ${pct(value)}`);
  scenarios.push({id:value,coverage,wrong:await page.locator('#calWrongTarget').innerText()});
 }
 await page.getByRole('combobox',{name:'Scenario',exact:true}).selectOption('gps_denial');
 await page.getByRole('button',{name:'Play',exact:true}).click();
 await page.waitForTimeout(200);
 await page.getByRole('button',{name:'Pause',exact:true}).click();
 for(const name of ['Follow','Course','Overhead'])await page.getByRole('button',{name,exact:true}).click();
 for(const name of ['Truth','Naive','Uncertainty','Buildings']){await page.getByRole('checkbox',{name,exact:true}).uncheck();await page.getByRole('checkbox',{name,exact:true}).check();}
 await page.getByRole('button',{name:/^Restart/}).click();
 await page.screenshot({path:'simulation-qa-desktop.png'});
 await page.setViewportSize({width:402,height:874});
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 if(overflow)throw Error('Mobile horizontal overflow');
 if(!await page.locator('#calWarning').isVisible())throw Error('Missing mobile calibration warning');
 await page.getByRole('combobox',{name:'Scenario',exact:true}).selectOption('imu_drift');
 if(!await page.locator('#calWrongTarget').innerText().then(s=>s.includes('1 of 13 TREAT')))throw Error('Wrong target denominator');
 await page.screenshot({path:'simulation-qa-mobile.png'});
 const recovery=[];
 for(const asset of ['replays','site']){
  const p=await page.context().newPage();let n=0;
  await p.route('**/assets/'+asset+'.json',async route=>{if(n++===0)await route.fulfill({status:503,body:'temporary test failure'});else await route.continue();});
  await p.goto(base+'/sim/');
  await p.getByRole('button',{name:/Retry/}).click();
  await p.waitForFunction(()=>{const t=document.querySelector('#scenTitle')?.textContent;return t&&t!=='Replay unavailable'&&t!=='Loading replay';});
  await p.locator('#errorCard').waitFor({state:'hidden'});
  recovery.push({asset,requests:n,recovered:true});await p.close();
 }
 const fallback=await page.context().newPage();
 await fallback.addInitScript(()=>{const old=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){if(String(type).includes('webgl'))return null;return old.call(this,type,...args);};});
 await fallback.goto(base+'/sim/');
 await fallback.getByText('3D view unavailable',{exact:true}).waitFor();
 await fallback.locator('#sceneMsg .summary').filter({hasText:'0 of 9 TREAT'}).waitFor();
 await fallback.close();
 if(errors.length)throw Error(errors.join(';'));
 return {status:'PASS',scenarios,recovery,mobileOverflow:overflow,webglFallback:true,pageErrors:errors};
}