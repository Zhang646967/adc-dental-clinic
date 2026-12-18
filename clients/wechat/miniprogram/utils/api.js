const config = require('../config');
let cookies = {};
let session = {};
let epoch = 0;

function absorb(response) {
  const raw = response.cookies || [];
  raw.forEach(value => {
    const parts = String(value).split(';');
    const pair = parts[0];
    const at = pair.indexOf('=');
    if (at > 0) {
      const key = pair.slice(0, at).trim();
      if (!key) return;
      const rawVal = pair.slice(at + 1).trim();
      const unquoted = rawVal.length >= 2 && rawVal.startsWith('"') && rawVal.endsWith('"')
        ? rawVal.slice(1, -1) : rawVal;
      const expired = parts.slice(1).some(attr => {
        const eq = attr.indexOf('=');
        if (eq <= 0) return false;
        return attr.slice(0, eq).trim().toLowerCase() === 'max-age' && Number(attr.slice(eq + 1).trim()) <= 0;
      });
      if (expired || !unquoted) delete cookies[key];
      else cookies[key] = rawVal;
    }
  });
}

function reset() { cookies = {}; session = {}; epoch += 1; }

function request(path, method = 'GET', data = {}) {
  const requestedEpoch=epoch;
  return new Promise((resolve, reject) => {
    const header = { 'content-type': 'application/x-www-form-urlencoded' };
    const jar = Object.keys(cookies).map(k => `${k}=${cookies[k]}`).join('; ');
    if (jar) header.Cookie = jar;
    if (method !== 'GET') {
      header['X-CSRFToken'] = session.csrf_token || '';
      header['X-ADC-Workspace'] = session.workspace_token || '';
      header['X-ADC-Account'] = session.account_token || '';
    }
    wx.request({url: `${config.apiBase}/api/mini/v1/${path}`, method, data, header,
      success(response) {
        if(requestedEpoch!==epoch){
          const error=new Error('就诊人或会话已变化，请在当前患者页面重新核对结果。');error.code='SUBJECT_CHANGED';reject(error);return;
        }
        absorb(response);
        const body = response.data || {};
        if (response.statusCode >= 200 && response.statusCode < 300 && body.ok === true) {
          if (body.data && body.data.csrf_token) {
            if(session.workspace_id!==body.data.workspace_id || session.subject_revision!==body.data.subject_revision || session.authenticated!==body.data.authenticated || session.account_name!==body.data.account_name || session.account_authenticated!==body.data.account_authenticated || session.mfa_phase!==body.data.mfa_phase){epoch+=1;getApp().globalData.review=null;getApp().globalData.returnSource=null;}
            session = body.data;
            if (!session.authenticated) { getApp().globalData.review = null; getApp().globalData.returnSource = null; }
          }
          resolve(body.data);
        } else {
          const message = body.message || body.error || (response.statusCode === 429 ? '操作频繁，请稍后重试。' : '服务暂时无法办理，请稍后核对。');
          const responseHeaders = response.header || {};
          const requestId = body.request_id || responseHeaders['X-Request-ID'] || responseHeaders['x-request-id'];
          const error = new Error(message + (requestId ? `（查询编号 ${requestId}）` : ''));
          error.status = response.statusCode;error.code=body.code;error.requestId=requestId;error.publicMessage=message;
          if(['SUBJECT_REQUIRED','WORKSPACE_CHANGED','ACCESS_DENIED'].includes(body.code)){getApp().globalData.review=null;getApp().globalData.returnSource=null;}
          if (response.statusCode === 401) { epoch+=1;session = {}; getApp().globalData.review = null; getApp().globalData.returnSource = null; }
          reject(error);
        }
      },
      fail() { const writing=method!=='GET';const error=new Error(writing?'连接中断，结果尚未确认。若刚刚提交，请先查看对应业务清单，再核对是否需要重试。':'暂时无法连接服务，请检查网络后重试。');error.code=writing?'NETWORK_UNCONFIRMED':'NETWORK_UNAVAILABLE';reject(error); }
    });
  });
}

async function bootstrap() { return request('session/'); }
async function signIn(username, password) {
  await bootstrap();
  return request('login/', 'POST', {username, password});
}
async function localSignIn(code,username,password,confirmed){
  await bootstrap();
  return request('account/local-login/','POST',{code,username,password,confirmed:confirmed?'on':''});
}
async function signOut() {
  await request('logout/', 'POST'); reset(); getApp().globalData.review = null;getApp().globalData.bookingIntent=null;getApp().globalData.returnSource=null;
}
function sessionInfo() { return session; }
function downloadRecordCopy(ticket) {
  const requestedEpoch=epoch;
  const jar=Object.keys(cookies).map(k=>`${k}=${cookies[k]}`).join('; ');
  return new Promise((resolve,reject)=>{
    wx.downloadFile({url:`${config.apiBase}/api/mini/v1/record-copies/download/?ticket=${encodeURIComponent(ticket)}`,
      header:{Cookie:jar},success(response){
        if(requestedEpoch!==epoch || response.statusCode!==200){
          if(response.tempFilePath)wx.getFileSystemManager().unlink({filePath:response.tempFilePath,fail(){}});
          reject(new Error(requestedEpoch!==epoch?'账号或就诊人已变化，请重新核对本申请。':'暂时无法领取，请重新读取申请；若权限或期限变化，请联系门店。'));return;
        }
        resolve(response.tempFilePath);
      },fail(){reject(new Error('文件传输中断，请从原申请重新领取。原办理历史保留。'));}});
  });
}
function showSubject(page){
  page.setData({patientName:session.patient_name||'',patientCapacity:session.acting_capacity||'',patientDelegated:!!session.delegated,
    patientMedical:session.delegated===true && session.medical===true});
}
async function selectSubject(subject){
  const next=await request('patients/select/','POST',{subject});
  getApp().globalData.review=null;getApp().globalData.returnSource=null;return next;
}
module.exports = {request, bootstrap, signIn, localSignIn, signOut, sessionInfo, reset, showSubject, selectSubject, downloadRecordCopy};
