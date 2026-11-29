/* Native JavaScript checks. They verify source/transport, not the WeChat runtime. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'../clients/wechat/miniprogram');
const app=JSON.parse(fs.readFileSync(path.join(root,'app.json')));
let checks=0;
const css=fs.readFileSync(path.join(root,'app.wxss'),'utf8').replace(/\/\*[\s\S]*?\*\//g,'');
for(const selector of css.matchAll(/(?:^|})\s*([^{}]+)\{/g)) {
  assert(!selector[1].includes('*'),'WeChat WXSS rejects universal selectors; use class or descendant selectors.');
}
checks++;
for(const page of app.pages){
  for(const ext of ['.js','.wxml']){assert(fs.existsSync(path.join(root,page+ext)));checks++;}
  const pageConfig=JSON.parse(fs.readFileSync(path.join(root,page+'.json'),'utf8'));
  assert(pageConfig && typeof pageConfig==='object' && !Array.isArray(pageConfig),page+' requires a page configuration object');checks++;
  const source=fs.readFileSync(path.join(root,page+'.js'),'utf8');new vm.Script(source,{filename:page});checks++;
  const markup=fs.readFileSync(path.join(root,page+'.wxml'),'utf8');
  const pageClass=markup.match(/<view\s+class="([^"]+)"/)?.[1]||'';
  assert(/\bon(?:Load|Show)\([^)]*\)\s*\{[^}]*\btextScale\.apply\(this\)/.test(source),page+' must apply the current font scale');
  assert(pageClass.includes('patient-flow')&&pageClass.includes('{{textScale}}'),page+' must bind the scale on the root view');
  assert(!/\b(?:wx|navigation)\.navigateTo\s*\(\s*\{[^}]*\/pages\/login\/index/.test(source),page+' must reset the stack on login');
  checks+=3;
  for(const match of markup.matchAll(/bind(?:tap|input|change|confirm)="([A-Za-z]\w*)"/g)){
    assert(new RegExp('(?:async\\s+)?'+match[1]+'\\s*\\(').test(source),page+' missing '+match[1]);checks++;
  }
}
// These page fixtures predate the shared font module and some capture navigation
// with a single URL recorder. Supply the real modules in their own wx sandbox.
const runInNewContext=vm.runInNewContext;
const fixtureModules=new Map(['text-scale','navigation'].map(name=>[
  '../../utils/'+name,fs.readFileSync(path.join(root,'utils',name+'.js'),'utf8')
]));
function fixtureModule(name,wx){
  const module={exports:{}};
  runInNewContext(fixtureModules.get(name),{module,wx});
  return module.exports;
}
vm.runInNewContext=(source,scope,...options)=>{
  if(scope&&typeof scope.Page==='function'&&typeof scope.require==='function'){
    const load=scope.require,wx=scope.wx||{};
    if(!wx.reLaunch&&wx.navigateTo)wx.reLaunch=wx.navigateTo;
    scope.require=name=>{
      if(name==='../../utils/text-scale')return fixtureModule(name,wx);
      const provided=load(name);
      if(name==='../../utils/navigation'&&wx.reLaunch&&typeof provided?.reLaunch!=='function'){
        return {...provided,reLaunch:fixtureModule(name,wx).reLaunch};
      }
      return provided;
    };
  }
  return runInNewContext(source,scope,...options);
};
const loginPaths=[];
const fixtureNavigation=fixtureModule('../../utils/navigation',{
  reLaunch:options=>loginPaths.push(options.url),
  navigateTo:()=>{throw Error('Login must reset the stack');}
});
fixtureNavigation.reLaunch({url:'/pages/login/index'});
assert.deepEqual(loginPaths,['/pages/login/index']);checks++;
const {dateTime,waitEntry}=require(path.join(root,'utils/format'));
assert.equal(dateTime('2026-10-20T16:15:00Z'),'2026-10-21 00:15');checks++;
const pendingOffer={state:'PENDING',status_label:'已到期，待前台重新安排',active:false};
const wait={state:'OFFERED',status_label:'等待确认',can_withdraw:true,offers:[pendingOffer]};
const expired=waitEntry(wait);
assert.equal(expired.status_label,pendingOffer.status_label);
assert.equal(expired.state,'OFFERED');
assert.equal(expired.can_withdraw,true);
assert.equal(waitEntry({...wait,offers:[{...pendingOffer,active:true}]}).status_label,'等待确认');
assert.equal(waitEntry({...wait,state:'WITHDRAWN',status_label:'已退出'}).status_label,'已退出');
checks+=5;
let last;
const appState={globalData:{review:{sensitive:'not persisted'}}};
global.getApp=()=>appState;
global.wx={request(options){last=options;},setStorage(){throw Error('session must stay in memory');}};
const api=require(path.join(root,'utils/api'));
const success=(data,cookies=[])=>last.success({statusCode:200,cookies,data:{ok:true,data}});
(async()=>{
  let p=api.bootstrap();assert.equal(last.method,'GET');success({csrf_token:'masked_csrf',authenticated:false},['csrftoken=secret; Path=/']);await p;checks++;
  assert.equal(appState.globalData.review,null);checks++;
  p=api.request('booking/preview/','POST',{slot:1});assert.equal(last.header['X-CSRFToken'],'masked_csrf');assert.equal(last.header.Cookie,'csrftoken=secret');success({proposal_token:'preview'});await p;checks+=2;
  p=api.request('session/');success({csrf_token:'rotated',workspace_token:'signed_workspace',authenticated:true},['sessionid=opaque; HttpOnly']);await p;
  p=api.request('booking/confirm/','POST',{proposal_token:'signed'});assert.equal(last.header['X-ADC-Workspace'],'signed_workspace');assert(last.header.Cookie.includes('sessionid=opaque'));success({id:1});await p;checks+=2;
  p=api.request('visits/');last.success({statusCode:403,data:{ok:false,message:'当前授权失效',request_id:'123'}});await assert.rejects(p,/当前授权失效/);checks++;
  p=api.request('booking/confirm/','POST',{});last.fail({errMsg:'sensitive implementation details'});await assert.rejects(p,/结果尚未确认/);checks++;
  p=api.request('discovery/index/');last.fail({errMsg:'private network detail'});await assert.rejects(p,e=>e.code==='NETWORK_UNAVAILABLE'&&!e.message.includes('结果尚未确认'));checks++;
  appState.globalData.review={private:'old patient preview'};
  p=api.request('visits/');last.success({statusCode:401,data:{ok:false,message:'请先登录'}});await assert.rejects(p,/请先登录/);
  assert.deepEqual(api.sessionInfo(),{});assert.equal(appState.globalData.review,null);checks+=2;
  p=api.signOut();success({csrf_token:'new'},['sessionid=; Max-Age=0']);await p;assert.deepEqual(api.sessionInfo(),{});assert.equal(appState.globalData.review,null);checks+=2;
  p=api.request('session/');success({csrf_token:'c',workspace_token:'w1',workspace_id:'ctx',subject_revision:1,subject_key:'self',authenticated:true});await p;
  const late=api.request('visits/'),oldResponse=last;
  appState.globalData.review={patient:'self'};
  p=api.selectSubject('grant:3');success({csrf_token:'c',workspace_token:'w2',workspace_id:'ctx',subject_revision:2,subject_key:'grant:3',authenticated:true});await p;
  oldResponse.success({statusCode:200,data:{ok:true,data:{patient:'old'}}});
  await assert.rejects(late,e=>e.code==='SUBJECT_CHANGED');assert.equal(appState.globalData.review,null);checks+=2;
  appState.globalData.review={patient:'current'};
  p=api.bootstrap();success({csrf_token:'c',workspace_token:'refreshed_signature',workspace_id:'ctx',subject_revision:2,subject_key:'grant:3',authenticated:true});await p;
  assert.equal(appState.globalData.review.patient,'current');checks++;
  p=api.bootstrap();success({csrf_token:'c',workspace_id:'pending-a',subject_revision:0,account_name:'pending-a',account_authenticated:true,authenticated:false,account_token:'account-a'});await p;
  const oldAccount=api.request('account/'),oldAccountResponse=last;
  p=api.request('account/local-login/','POST',{code:'one-use'});assert.equal(last.header['X-ADC-Account'],'account-a');success({csrf_token:'new-c',workspace_id:'pending-b',subject_revision:0,account_name:'pending-b',account_authenticated:true,authenticated:false,account_token:'account-b'});await p;
  oldAccountResponse.success({statusCode:200,data:{ok:true,data:{phone:'PRIVATE_OLD_ACCOUNT'}}});await assert.rejects(oldAccount,e=>e.code==='SUBJECT_CHANGED');checks+=2;
  p=api.bootstrap();success({csrf_token:'c',workspace_id:'pending-b',subject_revision:0,account_name:'pending-b',account_authenticated:true,authenticated:false,account_token:'account-b'},['sessionid=copy-account-session; HttpOnly']);await p;
  let download,discarded;wx.downloadFile=o=>{download=o;};wx.getFileSystemManager=()=>({unlink:o=>{discarded=o.filePath;}});
  p=api.downloadRecordCopy('signed-private-ticket');assert(download.header.Cookie.includes('sessionid=copy-account-session'));assert(download.url.includes('ticket=signed-private-ticket'));download.success({statusCode:200,tempFilePath:'/private/valid.pdf'});assert.equal(await p,'/private/valid.pdf');checks+=3;
  p=api.downloadRecordCopy('second-ticket');api.reset();download.success({statusCode:200,tempFilePath:'/private/old-account.pdf'});await assert.rejects(p,/账号或就诊人已变化/);assert.equal(discarded,'/private/old-account.pdf');checks+=2;
  let compiler={status:'not_run'};
  if(process.env.ADC_WECHAT_COMPILER_DIR){
    const os=require('node:os'),{spawnSync}=require('node:child_process');
    const output=fs.mkdtempSync(path.join(os.tmpdir(),'adc-wechat-compile-'));
    const styles=['app.wxss', ...app.pages.map(page=>page+'.wxss').filter(file=>fs.existsSync(path.join(root,file)))];
    try{
      for(const [binary,args] of [['wcc',['-o',path.join(output,'wxml.js'),...app.pages.map(p=>p+'.wxml')]],['wcsc',['-lc','-js','-o',path.join(output,'wxss.js'),...styles]]]){
        const result=spawnSync(path.join(process.env.ADC_WECHAT_COMPILER_DIR,binary),args,{cwd:root,encoding:'utf8',timeout:30000});
        assert.equal(result.status,0,binary+': '+result.stderr);
      }
      compiler={status:'passed',wxml_pages:app.pages.length,wxss_files:styles.length,scope:'Official offline syntax only; not an IDE preview or WeChat runtime'};
    }finally{fs.rmSync(output,{recursive:true,force:true});}
  }
  const services=await require('./verify_native_services.cjs').verify();
  const plans=await require('./verify_native_plans.cjs').verify();
  const consents=await require('./verify_native_consents.cjs').verify();
  const medical=await require('./verify_native_medical.cjs').verify();
  const discovery=await require('./verify_native_discovery.cjs').verify();
  const accounts=await require('./verify_native_accounts.cjs').verify();
  const wechat=await require('./verify_native_wechat.cjs').verify();
  const profiles=await require('./verify_native_profiles.cjs').verify();
  const alignment=await require('./verify_native_alignment.cjs').verify();
  const patient_cash=await require('./verify_patient_cash_wechat.cjs').verify();
  const patient_funds=await require('./verify_patient_cash_wechat.cjs').verifyFunds();
  const record_copies=await require('./verify_native_record_copies.cjs').verify();
  const return_sources=require('../checks/test_return_sources_node.cjs');
  const visit_checkout=require('../checks/test_visit_checkout_node.cjs');
  const recall_handoff=require('../checks/test_recall_handoff_node.cjs');
  const role_gui=require('../checks/test_role_gui_node.cjs');
  const report_notices=require('../checks/test_report_notices_node.cjs');
  const report_pages=await require('../checks/test_report_pages_node.cjs').verify();
  const billing_pages=await require('../checks/test_billing_pages_node.cjs').verify();
  const reschedule_compare=require('../checks/test_reschedule_compare_node.cjs');
  const visit_detail_gui=await require('../checks/test_visit_detail_gui_node.cjs')();
  const text_scale=require('../checks/test_text_scale_node.cjs');
  console.log(JSON.stringify({passed:true,checks,services,plans,consents,medical,discovery,accounts,wechat,profiles,alignment,patient_cash,patient_funds,record_copies,return_sources,visit_checkout,recall_handoff,role_gui,report_notices,report_pages,billing_pages,reschedule_compare,visit_detail_gui,text_scale,compiler,scope:'native source, handlers, timezone, session/CSRF transport, expiry and uncertain-network response; not a WeChat-runtime execution'}));
})().catch(e=>{console.error(e.message);process.exitCode=1;}).finally(()=>{vm.runInNewContext=runInNewContext;});
