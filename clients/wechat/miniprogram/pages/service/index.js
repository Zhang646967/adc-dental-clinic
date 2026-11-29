const textScale=require('../../utils/text-scale');
const navigation=require('../../utils/navigation');
const api=require('../../utils/api');
const {showError}=require('../../utils/format');
const intent=require('../../utils/booking-intent');
Page({
  data:{authenticated:false,subjectRequired:false,service:null,busy:false,error:'',readOnly:false,environmentLabel:''},
  onLoad(query){ api.showSubject(this);this.id=query.id;},
  async onShow(){textScale.apply(this); api.showSubject(this);await this.load();},
  async load(){
    if(this.data.busy)return;
    this.setData({busy:true,error:'',service:null});
    try{
      const session=await api.bootstrap();api.showSubject(this);
      this.setData({authenticated:session.authenticated,subjectRequired:!!session.subject_required});
      if(!/^[1-9][0-9]{0,17}$/.test(String(this.id)) || !Number.isSafeInteger(Number(this.id)))throw Error('服务链接无效，请返回服务目录。');
      const service=await api.request(session.authenticated&&!session.subject_required?`services/${this.id}/`:`discovery/services/${this.id}/`);
      this.setData({service,busy:false,readOnly:session.read_only,environmentLabel:session.environment_label||''});
    }catch(e){showError(this,e);}
  },
  book(){
    const s=this.data.service;
    if(!s||this.data.readOnly||this.data.busy)return;
    if(!s.self_booking&&s.category==='CHILDREN'){
      intent.remember(getApp(),s.id,s.clinic,null,s.default_day,s.category);
      if(api.sessionInfo().account_authenticated)navigation.navigateTo({url:'/pages/patients/index'});
      else navigation.reLaunch({url:'/pages/login/index'});
      return;
    }
    if(!s.self_booking)return;
    if(!this.data.authenticated||this.data.subjectRequired){
      intent.remember(getApp(),s.id,s.clinic,null,s.default_day,s.category);
      if(!this.data.authenticated)navigation.reLaunch({url:'/pages/login/index'});
      else navigation.navigateTo({url:'/pages/patients/index'});
      return;
    }
    navigation.navigateTo({url:`/pages/booking/index?clinic=${s.clinic}&service=${s.id}${s.default_day?'&day='+s.default_day:''}`});
  },
  /* A service that needs clinic verification (children, guardian checks) uses
     the published clinic contact instead of an unverified self-service booking. */
  contact(){
    const s=this.data.service;
    if(!s||this.data.busy)return;
    if(s.phone){
      wx.makePhoneCall({phoneNumber:String(s.phone),fail:()=>navigation.navigateTo({url:'/pages/help/index'})});
      return;
    }
    navigation.navigateTo({url:'/pages/help/index'});
  }
});
