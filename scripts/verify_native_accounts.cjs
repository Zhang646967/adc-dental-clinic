/* Actual Page handlers, simulated transport/consent. HTTP and WeChat are separate. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'../clients/wechat/miniprogram'),intent=require(path.join(root,'utils/booking-intent'));
const plain=x=>JSON.parse(JSON.stringify(x)),pending={authenticated:false,account_authenticated:true,account_name:'synthetic-account',workspace_id:'account-a',subject_revision:0,read_only:false,identity_provider:'local'};
const profile={account_name:'synthetic-account',enrollment_required:true,password_ready:false,phone:null,identities:[{id:5,revision:1,provider:'LOCAL'}],cases:[]};
function page(name,options={}){
 let definition,bootstraps=0;const calls=[],navigation=[],session={...pending,...options.session},state={globalData:{review:null,bookingIntent:null}};
 const wx={...Object.fromEntries(['navigateTo','reLaunch','redirectTo'].map(m=>[m,o=>navigation.push({method:m,...o})])),showModal:o=>o.success({confirm:options.consent!==false}),login:o=>options.wechatError?o.fail():o.success({code:'provider-one-use-code'})};
 const api={bootstrap:async()=>{bootstraps++;return session;},sessionInfo:()=>session,signOut:async()=>{},signIn:async(username,password)=>{
  calls.push({route:'login/',data:{username,password}});if(options.loginError)throw options.loginError;return session;
 },localSignIn:async(code,username,password,confirmed)=>{
  calls.push({route:'account/local-login/',data:{code,username,password,confirmed}});if(options.loginError)throw options.loginError;return session;
 },request:async(route,method='GET',data)=>{calls.push({route,method,data});if(options.request)return options.request(route,method,data);if(route==='account/')return plain(profile);if(route==='discovery/')return {clinics:[{id:1,name:'合成长沙一店'},{id:2,name:'合成长沙二店'}]};throw Error('Unexpected '+route);}};
 const format={exports:{}};vm.runInNewContext(fs.readFileSync(path.join(root,'utils/format.js'),'utf8'),{module:format,wx});
 vm.runInNewContext(fs.readFileSync(path.join(root,'pages',name,'index.js'),'utf8'),{Page:p=>definition=p,wx,getApp:()=>state,require:n=>n.endsWith('/navigation')?{navigateTo:wx.navigateTo,reLaunch:wx.reLaunch,redirectTo:wx.redirectTo,consume:()=>null}:n.endsWith('/api')?api:n.endsWith('/format')?format.exports:n.endsWith('/config')?(options.config||{}):intent});
 const p={...definition,data:plain(definition.data),setData:v=>Object.assign(p.data,v)};
 return {p,session,calls,navigation,state,get bootstraps(){return bootstraps;}};
}
const input=(field,value)=>({currentTarget:{dataset:{field}},detail:{value}});
async function verify(){
 const details=[];const test=async(n,f)=>{await f();details.push(n);};
 await test('Failed WeChat account association stays on login with its error and can retry with fresh context',async()=>{
  let attempts=0;const denied=Object.assign(new Error('账号或密码核对未通过（查询编号 trial-request）'),{status:401});
  const d=page('login',{session:{account_authenticated:false},request:async()=>{if(++attempts===1)throw denied;return {...pending,authenticated:true};}});
  intent.remember(d.state,22,2);d.p.setData({authConfirmed:true,passwordMode:true,username:'old-patient',password:'wrong-password'});
  await d.p.associateWechat();assert.equal(d.p.data.error,denied.message);assert.equal(d.p.data.password,'');assert.equal(d.p.data.username,'old-patient');assert.equal(d.p.data.passwordMode,true);assert.equal(d.p.data.authConfirmed,true);assert.equal(d.p.data.busy,false);assert.equal(d.navigation.length,0);assert.equal(d.bootstraps,1);assert.equal(d.state.globalData.bookingIntent.service,22);
  d.p.setData({password:'correct-password'});await d.p.associateWechat();assert.equal(d.bootstraps,2);assert.equal(d.calls.length,2);assert.equal(d.p.data.error,'');assert.equal(d.p.data.password,'');assert.equal(d.navigation.length,1);assert(d.navigation[0].url.includes('/pages/booking/index?service=22&clinic=2'));assert.equal(d.state.globalData.bookingIntent,null);
  assert.deepEqual(plain(d.calls[1].data),{code:'provider-one-use-code',confirmed:'on',username:'old-patient',password:'correct-password'});
 });
 await test('Wrong original password remains visible without resetting the login form',async()=>{
  const denied=Object.assign(new Error('账号或密码核对未通过'),{status:401});const d=page('login',{session:{account_authenticated:false},loginError:denied});d.p.setData({username:'original-patient',password:'wrong-password',passwordMode:true});await d.p.login();assert.equal(d.p.data.error,denied.message);assert.equal(d.p.data.username,'original-patient');assert.equal(d.p.data.password,'');assert.equal(d.p.data.passwordMode,true);assert.equal(d.p.data.busy,false);assert.equal(d.navigation.length,0);
 });
 await test('MFA pauses native sign-in and verifies only the submitted password and factor', async () => {
  const d = page('login', {
   session: {account_authenticated:false, mfa_phase:'verify'},
   request: async () => ({...pending, authenticated:true})
  });
  d.p.setData({username:'original-patient', password:'original-password'});
  await d.p.login();
  assert.equal(d.p.data.mfaPhase, 'verify');
  assert.equal(d.p.data.password, '');
  assert.equal(d.navigation.length, 0);
  d.p.setData({mfaPassword:'current-password', mfaCode:'123456'});
  await d.p.verifyMfa();
  assert.deepEqual(plain(d.calls[1]), {route:'auth/mfa/verify/', method:'POST',
   data:{password:'current-password', code:'123456'}});
  assert.equal(d.p.data.mfaCode, '');
  assert.equal(d.p.data.mfaPassword, '');
  assert.equal(d.navigation.length, 1);
 });
 await test('An enrollment-only session cannot enter the account page and can sign out', async () => {
  const d = page('login', {session:{account_authenticated:false, mfa_phase:'enroll'}});
  await d.p.onLoad();
  assert.equal(d.p.data.mfaPhase, 'enroll');
  assert.equal(d.navigation.length, 0);
  await d.p.cancelMfa();
  assert.equal(d.p.data.mfaPhase, '');
 });
 await test('Expired protected-page sessions still return to login and subject selection remains enforced',async()=>{
  const d=page('account',{request:async()=>{throw Object.assign(new Error('请先登录'),{status:401});}});await d.p.onShow();assert.equal(d.navigation[0].url,'/pages/login/index');assert.equal(d.p.data.profile,null);
 });
 await test('pending login preserves service intent while opening enrollment account',async()=>{
  const d=page('login');intent.remember(d.state,22,2);await d.p.onLoad();assert.equal(d.navigation[0].url,'/pages/account/index');assert.equal(d.state.globalData.bookingIntent.service,22);
 });
 await test('local login requires consent and clears credential/password on failure',async()=>{
  const d=page('login',{session:{account_authenticated:false},loginError:new Error('核对未通过')});d.p.setData({localCode:'private-code',password:'private-password'});
  await d.p.localLogin();assert.equal(d.calls.length,0);d.p.consent({detail:{value:['agree']}});await d.p.localLogin();assert.equal(d.calls.length,1);assert.equal(d.p.data.localCode,'');assert.equal(d.p.data.password,'');
 });
 await test('course role changes prefill the regular login and require a separate submit', async () => {
  const invite = 'A'.repeat(43);
  const d = page('login', {session: {account_authenticated: false}, request: async (route, method, fields) => {
   assert.equal(route, 'auth/course-role/');
   assert.equal(method, 'POST');
   assert.equal(fields.invite, invite);
   if (!fields.role) return {roles: [{id: 'owner', label: '患者本人'}, {id: 'delegate', label: '预约代办'}]};
   return {username: fields.role, password: 'fixture-password-' + fields.role};
  }});
  await d.p.onLoad({course: invite});
  assert.equal(d.p.data.courseRoles.length, 2);
  for (const role of ['owner', 'delegate']) {
   await d.p.fillCourseRole({currentTarget: {dataset: {role}}});
   assert.equal(d.p.data.username, role);
   assert.equal(d.p.data.password, 'fixture-password-' + role);
  }
  assert.equal(d.calls.length, 3);
  assert.equal(d.navigation.length, 0);
  await d.p.login();
  assert.equal(d.calls[3].route, 'login/');
  assert.equal(d.calls[3].data.username, 'delegate');
  assert.equal(d.p.data.password, '');
 });
 await test('Only a public experience package lists guest patient roles; filling still waits for normal login', async () => {
  const config={mode:'experience',publicTrialRoles:true};
  const options={config,session:{account_authenticated:false},request:async(route,method,data)=>{
   assert.equal(route,'auth/course-role/');assert.equal(method,'POST');
   assert.deepEqual(plain(data),data.role?{trial:'public',role:'owner'}:{trial:'public'});
   return data.role?{username:'trial_owner',password:'synthetic-only'}:{roles:[{id:'owner',label:'患者本人'}]};
  }};
  const d=page('login',options);await d.p.onLoad();await d.p.fillCourseRole({currentTarget:{dataset:{role:'owner'}}});
  assert.equal(d.p.data.username,'trial_owner');assert.equal(d.calls.length,2);assert.equal(d.navigation.length,0);
  await d.p.login();assert.equal(d.calls[2].route,'login/');assert.equal(d.p.data.password,'');
  for(const flags of [{mode:'experience'},{mode:'local',publicTrialRoles:true}]){
   const manual=page('login',{...options,config:flags});await manual.p.onLoad();assert.equal(manual.calls.length,0);
  }
  const invalid=page('login',options);await invalid.p.onLoad({course:'bad'});assert.equal(invalid.calls.length,0);
  const expired=page('login',{...options,request:async(route,method,data)=>{
   assert.ok(data.invite);assert.equal(data.trial,undefined);throw Object.assign(Error('expired'),{status:404});
  }});await expired.p.onLoad({course:'B'.repeat(43)});assert.equal(expired.calls.length,1);assert.equal(expired.p.data.courseRoles.length,0);
 });
 await test('manual login remains available with a missing or expired course invitation', async () => {
  const denied = Object.assign(new Error('expired'), {status: 404});
  for (const options of [{}, {course: 'B'.repeat(43)}]) {
   const d = page('login', {session: {account_authenticated: false}, request: async () => { throw denied; }});
   await d.p.onLoad(options);
   assert.equal(d.p.data.courseRoles.length, 0);
   assert.equal(d.calls.length, options.course ? 1 : 0);
   d.p.field(input('username', 'manual-user'));
   d.p.field(input('password', 'manual-password'));
   await d.p.login();
   assert.equal(d.calls.at(-1).route, 'login/');
   assert.equal(d.calls.at(-1).data.username, 'manual-user');
  }
 });
 await test('profile refresh failure clears previously displayed private account',async()=>{
  let failed=false;const d=page('account',{request:async()=>{if(failed)throw Error('授权已变化');return plain(profile);}});
  await d.p.onShow();assert(d.p.data.profile);failed=true;await d.p.load();assert.equal(d.p.data.profile,null);
 });
 await test('account switch clears private input before displaying another profile',async()=>{
  const d=page('account');await d.p.onShow();d.p.setData({phoneCode:'prior-code',newPassword:'prior-secret',unlinkPassword:'prior-secret'});d.session.workspace_id='account-b';await d.p.onShow();
  assert.equal(d.p.data.phoneCode,'');assert.equal(d.p.data.newPassword,'');assert.equal(d.p.data.unlinkPassword,'');
 });
 await test('phone refusal sends no mutation',async()=>{
  const d=page('account',{consent:false});d.p.setData({phoneCode:'code'});await d.p.phone();assert.equal(d.calls.length,0);
 });
 await test('phone confirmation sends only own one-use proof and clears input',async()=>{
  const d=page('account',{request:async()=>plain(profile)});d.p.setData({phoneCode:'proof'});await d.p.phone();assert.deepEqual(plain(d.calls[0].data),{code:'proof',confirmed:'on'});assert.equal(d.p.data.phoneCode,'');
 });
 await test('password setup uses fresh credential and removes both private passwords',async()=>{
  const d=page('account',{request:async()=>plain(profile)});d.p.setData({loginCode:'fresh',newPassword:'new-private',repeatPassword:'new-private'});await d.p.password();assert.equal(d.calls[0].route,'account/password/');assert.equal(d.p.data.loginCode,'');assert.equal(d.p.data.newPassword,'');assert.equal(d.p.data.repeatPassword,'');
 });
 await test('explicit activation resumes exact service only after returned patient authority',async()=>{
  const d=page('account',{request:async()=>({...pending,authenticated:true})});intent.remember(d.state,22,2);await d.p.activate();assert.equal(d.calls[0].route,'account/activate/');assert.equal(d.navigation[0].url,'/pages/booking/index?service=22&clinic=2');assert.equal(d.state.globalData.bookingIntent,null);
 });
 await test('new enrollment preserves selected non-first clinic and edits invalidate preview',async()=>{
  const d=page('enrollment',{request:async r=>r==='discovery/'?{clinics:[{id:1,name:'一店'},{id:2,name:'二店'}]}:{proposal_token:'signed-original',rows:[]}});intent.remember(d.state,22,2);d.p.onLoad({});await d.p.onShow();
  d.p.field(input('name','合成本人'));await d.p.preview();assert.equal(d.calls.at(-1).data.clinic,2);assert(d.p.data.preview);d.p.field(input('phone','00000000000'));assert.equal(d.p.data.preview,null);
 });
 await test('invalid enrollment case link never becomes a new application',async()=>{
  const d=page('enrollment');d.p.onLoad({case:'../1'});await d.p.onShow();assert.equal(d.calls.length,0);assert.equal(d.p.data.invalidLink,true);
 });
 await test('account change clears existing enrollment draft and signed preview',async()=>{
  const d=page('enrollment');d.p.onLoad({});await d.p.onShow();d.p.field(input('name','PRIVATE_OLD_NAME'));d.p.setData({preview:{proposal_token:'old-account'},patientMessage:'private-message'});d.session.workspace_id='account-b';await d.p.onShow();
  assert.equal(d.p.data.form.name,'');assert.equal(d.p.data.preview,null);assert.equal(d.p.data.patientMessage,'');assert.equal(d.p.data.clinics.length,0);
 });
 await test('uncertain enrollment retry retains identical signed operation and freezes edits',async()=>{
  let count=0;const d=page('enrollment',{request:async r=>{
   if(r.endsWith('/confirm/')){count++;if(count===1){const e=new Error('结果尚未确认');e.code='NETWORK_UNCONFIRMED';throw e;}return {repeated:true};}return {};
  }});d.p.setData({preview:{proposal_token:'one-signed-operation'}});await d.p.confirm();assert.equal(d.p.data.uncertain,true);d.p.field(input('name','must not change'));d.p.revise();assert(d.p.data.preview);assert.equal(d.p.data.form.name,'');await d.p.confirm();
  assert.deepEqual(plain(d.calls[0].data),plain(d.calls[1].data));assert.equal(d.p.data.uncertain,false);assert.equal(d.navigation[0].url,'/pages/account/index');
 });
 await test('read-only clients cannot issue account mutations or enrollment submission',async()=>{
  const a=page('account');a.p.setData({readOnly:true,phoneCode:'proof',loginCode:'code',newPassword:'secret',repeatPassword:'secret',unlinkPassword:'secret'});await a.p.phone();await a.p.password();await a.p.unlink({currentTarget:{dataset:{id:5,revision:1}}});assert.equal(a.calls.length,0);
  const e=page('enrollment');e.p.setData({readOnly:true,preview:{proposal_token:'old'}});await e.p.preview();await e.p.confirm();assert.equal(e.calls.length,0);
 });
 await test('unlink submits own selected identity/version without patient fields',async()=>{
  const d=page('account',{request:async()=>plain(profile)});d.p.setData({unlinkPassword:'private-fallback'});await d.p.unlink({currentTarget:{dataset:{id:5,revision:2}}});assert.deepEqual(plain(d.calls[0].data),{identity:5,revision:2,password:'private-fallback',confirmed:'on'});assert.equal(d.p.data.unlinkPassword,'');
 });
 await test('Ordinary WeChat login ignores populated and collapsed old-account fields',async()=>{
  const d=page('login',{session:{account_authenticated:false},request:async()=>plain(pending)});await d.p.wechatLogin();assert.equal(d.calls.length,0);
  d.p.setData({authConfirmed:true,passwordMode:true,username:'retained-original',password:'unused-password'});
  await d.p.wechatLogin();assert.equal(d.calls[0].route,'auth/wechat/');assert.deepEqual(plain(d.calls[0].data),{code:'provider-one-use-code',confirmed:'on'});assert.equal(d.navigation[0].url,'/pages/account/index');
  d.p.togglePassword();await d.p.wechatLogin();assert.deepEqual(plain(d.calls[1].data),{code:'provider-one-use-code',confirmed:'on'});
  await d.p.associateWechat();assert.equal(d.calls.length,2);assert(d.p.data.error.includes('密码'));
  const markup=fs.readFileSync(path.join(root,'pages/login/index.wxml'),'utf8');
  assert(markup.includes('bindtap="associateWechat"'));
 });
 await test('WeChat platform refusal cannot create an ADC login',async()=>{
  const d=page('login',{wechatError:true});d.p.setData({authConfirmed:true});await d.p.wechatLogin();assert.equal(d.calls.length,0);assert(d.p.data.error);assert.equal(d.p.data.busy,false);
 });
 await test('Mini-program never offers or invokes demo SMS login',async()=>{
  const d=page('login',{session:{account_authenticated:false,auth_capabilities:{sms_enabled:true,sms_demo:true,wechat_mini:false}}});await d.p.onLoad();assert.equal(d.p.data.realSmsAvailable,false);assert.equal(d.p.data.smsMode,false);assert.equal(d.p.data.passwordMode,true);
  d.p.setData({phone:'00000000110',authConfirmed:true,smsChallenge:'old-demo',smsCode:'123456'});await d.p.sendSms();await d.p.smsLogin();assert.equal(d.calls.length,0);
  const markup=fs.readFileSync(path.join(root,'pages/login/index.wxml'),'utf8');assert(markup.includes('wx:if="{{realSmsAvailable}}"'));assert(!markup.includes('测试号码'));assert(!markup.includes('test_code'));
 });
 await test('WeChat-first login does not add a phone or password prerequisite',async()=>{
  const d=page('login',{session:{account_authenticated:false,auth_capabilities:{wechat_mini:true,sms_enabled:true,sms_demo:true}},request:async()=>plain(pending)});await d.p.onLoad();assert.equal(d.p.data.smsMode,false);assert.equal(d.p.data.passwordMode,false);d.p.setData({authConfirmed:true});await d.p.wechatLogin();assert.deepEqual(plain(d.calls[0].data),{code:'provider-one-use-code',confirmed:'on'});
 });
 await test('Only real SMS uses the provider challenge; no test code is displayed',async()=>{
  const d=page('login',{session:{account_authenticated:false,auth_capabilities:{sms_enabled:true,sms_demo:false}},request:async route=>route.endsWith('/send/')?{challenge:'one-challenge',demo:false}:plain(pending)});await d.p.onLoad();d.p.setData({phone:'13800000000',authConfirmed:true});await d.p.sendSms();assert(d.p.data.smsNotice.includes('提交发送'));assert(!d.p.data.smsNotice.includes('undefined'));d.p.setData({smsCode:'123456'});await d.p.smsLogin();assert.deepEqual(plain(d.calls[1].data),{phone:'13800000000',challenge:'one-challenge',code:'123456',confirmed:'on'});assert.equal(d.p.data.smsCode,'');assert.equal(d.p.data.smsNotice,'');
 });
 await test('Provider change to demo cannot expose or consume a returned test challenge',async()=>{
  const d=page('login',{request:async()=>({challenge:'demo-challenge',demo:true,test_code:'123456'})});d.p.setData({realSmsAvailable:true,authConfirmed:true,phone:'13800000000'});await d.p.sendSms();assert.equal(d.p.data.smsChallenge,'');assert.equal(d.p.data.smsNotice,'');assert(d.p.data.error);assert.equal(d.calls.length,1);
 });
 await test('Account view has no simulated phone/password proof controls',async()=>{
  const d=page('account',{session:{auth_capabilities:{sms_enabled:true,sms_demo:true}}});await d.p.onShow();assert.equal(d.p.data.realSmsAvailable,false);d.calls.length=0;await d.p.sendPhoneSms();await d.p.bindPhoneSms();assert.equal(d.calls.length,0);const markup=fs.readFileSync(path.join(root,'pages/account/index.wxml'),'utf8');for(const text of ['本地手机授权码','绑定合成号码','新本地授权码','test_code'])assert(!markup.includes(text));assert(markup.includes('wx:if="{{realSmsAvailable}}"'));
 });
 await test('Current account WeChat binding keeps the own-account endpoint',async()=>{
  const d=page('account',{request:async()=>plain(profile)});await d.p.bindWechat();assert.equal(d.calls[0].route,'account/wechat/bind/');assert.deepEqual(plain(d.calls[0].data),{code:'provider-one-use-code',confirmed:'on'});
 });
 await test('Phone denial does nothing and phone approval sends only the one-use provider code',async()=>{
  const d=page('account',{request:async()=>plain(profile)});await d.p.wechatPhone({detail:{}});assert.equal(d.calls.length,0);await d.p.wechatPhone({detail:{code:'one-use-phone-code'}});assert.equal(d.calls[0].route,'account/phone/wechat/');assert.deepEqual(plain(d.calls[0].data),{code:'one-use-phone-code',confirmed:'on'});
 });
 await test('Account switch clears SMS challenge and contact inputs',async()=>{
  const d=page('account');await d.p.onShow();d.p.setData({smsPhone:'13800000000',smsCode:'123456',smsChallenge:'old',smsNotice:'old code'});d.session.workspace_id='account-b';await d.p.onShow();for(const key of ['smsPhone','smsCode','smsChallenge','smsNotice'])assert.equal(d.p.data[key],'');
 });
 await test('Read-only clients cannot bind WeChat or send/confirm phone SMS',async()=>{
  const d=page('account');d.p.setData({readOnly:true});await d.p.bindWechat();await d.p.wechatPhone({detail:{code:'one-use-code'}});await d.p.sendPhoneSms();await d.p.bindPhoneSms();assert.equal(d.calls.length,0);
 });
 return {passed:true,cases:details.length,details,scope:'actual Page handlers with mocked transport/consent; not HTTP, official compilation or WeChat runtime'};
}
module.exports={verify};
