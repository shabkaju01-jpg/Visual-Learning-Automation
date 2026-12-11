const {chromium}=require('playwright');const path=require('path');const fs=require('fs');
(async()=>{
 const [h,png,pdf]=process.argv.slice(2);
 if(!h||!png||!pdf){console.error('Usage: node render.js <html> <png> <pdf>');process.exit(1);}
 if(!fs.existsSync(h)){console.error('HTML file not found: '+h);process.exit(1);}
 const b=await chromium.launch({headless:true});
 try{
  const page=await b.newPage({viewport:{width:1600,height:900}});
  page.on('console',m=>console.log('[page]',m.text()));
  page.on('pageerror',e=>console.error('[page error]',e));
  const url='file://'+path.resolve(h);
  console.log('Loading:',url);
  await page.goto(url,{waitUntil:'networkidle',timeout:30000});
  await page.waitForTimeout(500);
  console.log('Rendering PNG...');
  await page.screenshot({path:png,fullPage:true});
  console.log('Rendering PDF...');
  await page.pdf({path:pdf,width:'16in',height:'9in',printBackground:true,preferCSSPageSize:true,margin:{top:'0',bottom:'0',left:'0',right:'0'}});
  if(!fs.existsSync(png)||fs.statSync(png).size===0){console.error('PNG not created');process.exit(1);}
  if(!fs.existsSync(pdf)||fs.statSync(pdf).size===0){console.error('PDF not created');process.exit(1);}
  console.log('Done. PNG:',fs.statSync(png).size,'bytes, PDF:',fs.statSync(pdf).size,'bytes');
 }finally{await b.close();}
})().catch(e=>{console.error(e);process.exit(1);});