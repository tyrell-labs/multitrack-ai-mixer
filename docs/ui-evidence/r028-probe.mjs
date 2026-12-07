import { chromium } from '@playwright/test';
const URL='http://127.0.0.1:8099/index.html', OUT='docs/ui-evidence';
const consoleErrors=[], pageErrors=[], logs=[];
const browser = await chromium.launch({args:['--autoplay-policy=no-user-gesture-required']});
const page = await browser.newPage({viewport:{width:1280,height:900}});
page.on('console', m=>{ if(m.type()==='error') consoleErrors.push(m.text()); else if(m.type()==='warning') logs.push('WARN:'+m.text()); });
page.on('pageerror', e=>pageErrors.push(String(e)));
await page.goto(URL,{waitUntil:'networkidle'});
await page.waitForTimeout(1500);
const probe = async (name, fn) => {
  try { const r = await fn(); console.log(name+' :: '+(r?JSON.stringify(r).slice(0,300):'done')); }
  catch(e){ console.log(name+' :: ERROR '+(e.message||e).slice(0,200)); }
};
// initial render ids
for (const id of ['track-1-det','track-1-chain','track-2-det','track-3-chain','session-meta','profile-line','analysis-status','master-lufs','master-tp','master-spectrum','descriptors','profile-card','decisions','btn-load-ref','btn-export-master','master-target','master-level','btn-apply-all','nl-apply','btn-undo','btn-redo','btn-play','btn-pause','btn-stop','ab-a','ab-b']) {
  await probe('exists '+id, ()=>page.$eval('#'+CSS.escape(id), el=>({tag:el.tagName, text:(el.textContent||'').trim().slice(0,80)})));
}
await probe('window fns', ()=>page.evaluate(()=>({img:$(`track-1-img`)?1:0, setChain:typeof window.setChainEnabled, getChain:typeof window.getChain, enh:typeof window.enhanceTrack, snd:typeof AudioEngine!=='undefined', sess:typeof window.Session, llm:typeof window.MixerLLM, lat:typeof window.attachLevelAutomation})));
await probe('canvas pixels spectrum', ()=>page.evaluate(()=>{const c=document.getElementById('master-spectrum'); if(!c) return 'no canvas'; const x=c.getContext('2d'); const d=x.getImageData(0,0,c.width,c.height).data; let nz=0; for(let i=3;i<d.length;i+=4) if(d[i]) nz++; return {w:c.width,h:c.height,nonzeroAlpha:nz}; }));
await page.screenshot({path:OUT+'/r028-final-initial.png'});
// clicks
const click = id => page.evaluate(i=>{const el=document.getElementById(i); if(!el) return 'missing'; el.click(); return 'clicked'}, id);
for (const id of ['btn-play','btn-pause','btn-stop','ab-a','ab-b','btn-undo','btn-redo','btn-load-ref','btn-export-plan','btn-export-mix','btn-export-master','master-level','btn-apply-all']) await probe('click '+id, ()=>click(id));
await probe('state after clicks', ()=>page.evaluate(()=>({playing:AudioEngine?AudioEngine.isPlaying:'no', ab:AudioEngine?AudioEngine._ab:'no', meta:document.getElementById('session-meta').textContent, lufs:document.getElementById('master-lufs').textContent})));
// per-track controls
await probe('track controls', ()=>page.evaluate(()=>{ const L=document.getElementById('track-1-level'), P=document.getElementById('track-1-pan'), M=document.getElementById('track-1-mute'), S=document.getElementById('track-1-solo'); const before={l:L.value,p:P.value,m:M.checked,s:S.checked}; L.value=-2; L.dispatchEvent(new Event('input',{bubbles:true})); P.value=0.5; P.dispatchEvent(new Event('input',{bubbles:true})); M.click(); S.click(); return {before, after:{l:L.value,p:P.value,m:M.checked,s:S.checked, engineLvl:AudioEngine.tracks[0].levelDb, engineMute:AudioEngine.tracks[0].mute}}; }));
// chain chips
await probe('chain chips', ()=>page.evaluate(()=>{ const chip=document.querySelector('#track-1-chain .chip'); if(!chip) return 'no chip'; const t0=chip.textContent, off=chip.classList.contains('off'); chip.click(); return {t0,off,to:chip.textContent,off2:chip.classList.contains('off'), setChain:typeof window.setChainEnabled, getChain:typeof window.getChain}; }));
// menu buttons
for (const g of ['menu-edit','menu-file','menu-view','menu-track']) await probe('menu '+g, ()=>page.evaluate(g=>{const b=document.getElementById(g); if(!b) return 'missing'; b.click(); const dd=document.querySelector('div[style*="position"]'); return {expanded:b.getAttribute('aria-expanded'), dropdownVisible: dd?dd.style.display:'?'};}, g));
// nl input
await probe('nl', ()=>page.evaluate(()=>{ const inp=document.getElementById('nl-input'), b=document.getElementById('nl-apply'); inp.value='make drums louder'; b.click(); return {status:document.getElementById('analysis-status')?document.getElementById('analysis-status').textContent:''}; }));
await page.screenshot({path:OUT+'/r028-final-interactions.png'});
console.log('CONSOLE_ERRORS='+consoleErrors.length, consoleErrors.slice(0,5));
console.log('PAGE_ERRORS='+pageErrors.length, pageErrors.slice(0,5));
await browser.close();
