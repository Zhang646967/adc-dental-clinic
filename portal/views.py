from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from workspaces.views import WorkspaceLoginView as LoginView
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from adc_core.http_support import EXPECTED_ERRORS, add_error
from adc_core.rules import RuleError
from adc_core.snapshots import reporting_snapshot
from registry.models import Clinic
from scheduling.resources import service_for
from scheduling.models import Visit
from portal.forms import BookingConfirmationForm, CancelForm, SlotFilterForm
from portal.availability_search import availability_result
from portal.examination_review import examination_summaries, published_examination
from portal.policies import patient_access, form_authority, read_form_authority
from portal.services import public_options, preview_booking, confirm_booking, cancel_booking
from portal import booking_recovery, report_followup, report_notices

class PortalLoginView(LoginView):
    login_channel='PATIENT'
    template_name = "portal/login.html"
    def get_success_url(self):
        return reverse("select_role")

    def chosen_service(self):
        from scheduling.service_content import positive_id
        from portal.service_catalogue import public_profiles
        raw=self.request.POST.get('booking_service','') if self.request.method=='POST' else self.request.GET.get('service','')
        selected=positive_id(raw)
        return next((p for p in public_profiles() if p.service_id==selected),None) if selected else None

    def get_context_data(self,**kwargs):
        from portal.auth_views import login_context
        context=super().get_context_data(**kwargs)
        context.update(login_context(self.request,form=context['form'],booking_service=self.chosen_service()))
        return context

    def post(self,request,*args,**kwargs):
        if request.POST.get('action') in ('send','confirm'):
            from portal.auth_views import sms
            return sms(request,inline=True)
        return super().post(request,*args,**kwargs)

    def get(self,request,*args,**kwargs):
        # A signed-in patient can continue without another password prompt.
        # Only read an existing context: GET never activates a role or creates it.
        if request.user.is_authenticated:
            from workspaces.context import existing_context,valid_context
            ctx=existing_context(request)
            if ctx and ctx.role=='PATIENT' and valid_context(request.user,ctx):
                profile=self.chosen_service()
                if profile:
                    from portal.profile_intent import capture
                    doctor=capture(request,profile.service_id)
                    from urllib.parse import urlencode
                    from portal.profile_intent import ENTRY,valid_day
                    query={'service':profile.service_id,'clinic':profile.service.department.clinic_id}
                    if doctor:query['dentist']=doctor
                    day=valid_day(request.session.get(ENTRY,{}).get('day'))
                    if day:query['day']=day
                    return redirect(reverse('portal_slots')+'?'+urlencode(query))
        return super().get(request,*args,**kwargs)

    def form_valid(self,form):
        response=super().form_valid(form)
        if response.status_code!=302:return response
        if response.url==reverse('patient_account'):
            from portal.account_access import remember_pending_service
            remember_pending_service(self.request,self.chosen_service().service_id if self.chosen_service() else None)
            return response
        # The ordinary authenticated activation completes first. This typed
        # service hint cannot choose a role, clinic scope or arbitrary URL.
        from portal.booking_intent import remember_service,destination_after_activation
        profile=self.chosen_service()
        if profile:
            remember_service(self.request,profile.service_id)
            destination=destination_after_activation(self.request)
            if destination:return redirect(destination)
        return response

@login_required(login_url="portal_login")
@require_GET
def home(request):
    ctx=getattr(request.user,'_adc_workspace',None)
    if ctx and ctx.medical_proxy_id and not ctx.patient_grant_id:return redirect('portal_medical_authorizations')
    from portal.patient_home import homepage
    from portal.policies import SubjectRequired
    try:overview=homepage(request.user, now=timezone.now())
    except SubjectRequired:return redirect('portal_subjects')
    return render(request, "portal/home.html", overview)

@login_required(login_url="portal_login")
@require_GET
def appointments(request):
    access=patient_access(request.user)
    qs=access.scope(Visit.objects.all()).select_related("clinic","dentist")
    queue=request.GET.get('queue','active')
    if queue not in ('active','history','all'): raise Http404
    counts={'active':qs.filter(status__in=['SCHEDULED','CHECKED_IN']).count(),'all':qs.count()}
    counts['history']=counts['all']-counts['active']
    if queue=='active':qs=qs.filter(status__in=['SCHEDULED','CHECKED_IN']).order_by('scheduled_start','pk')
    elif queue=='history':qs=qs.exclude(status__in=['SCHEDULED','CHECKED_IN'])
    return render(request,"portal/appointments.html",{"page":Paginator(qs,10).get_page(request.GET.get("page")),
        'queue':queue,'queues':[(k,n,counts[k]) for k,n in [('active','待到诊与已到诊'),('history','历史与改期记录'),('all','全部')]],
        'report_unread_count': report_notices.unread_count(access)})


SLOT_FILTERS = ('clinic', 'service', 'dentist', 'day', *report_followup.FIELDS)


def _slots_url(filters, mode):
    query = {key: filters[key] for key in SLOT_FILTERS if key in filters}
    if mode == 'doctor':
        query['by'] = mode
    url = reverse('portal_slots')
    return f'{url}?{urlencode(query)}' if query else url

@login_required(login_url="portal_login")
@require_GET
def slots(request):
    patient_access(request.user)
    mode = 'doctor' if request.GET.get('by') == 'doctor' else 'date'
    query = {key: request.GET[key] for key in SLOT_FILTERS if key in request.GET}
    try:
        followup = report_followup.binding(request.GET)
    except RuleError as exc:
        return render(request, 'portal/followup_recovery.html', {'problem': str(exc)}, status=409)
    followup_visit = followup['followup_visit'] if followup else None
    dates = None
    from scheduling.service_content import positive_id
    from portal.service_catalogue import public_profiles
    from portal.discovery import service_discovery
    selected=positive_id(query.get('service',''))
    profile=next((p for p in public_profiles() if p.service_id==selected),None) if selected else None
    if followup:
        try:
            clinic_id, service_id = positive_id(query.get('clinic')), positive_id(query.get('service'))
            available = report_followup.selection(request.user, followup, clinic_id=clinic_id, service_id=service_id)
            dates = dict(first=available.first_day.isoformat(), last=available.last_day.isoformat())
            query.setdefault('day', dates['first'])
        except RuleError as exc:
            return render(request, 'portal/followup_recovery.html',
                {'problem': str(exc), 'visit_id': followup_visit}, status=409)
    elif profile and 'day' not in query:
        doctor=positive_id(query.get('dentist',''))
        if not doctor or any(d.pk==doctor for d in profile.service.public_dentists):
            info=service_discovery(selected,dentist_id=doctor)
            if info['default_day']:query['day']=info['default_day']
        if not query.get('clinic'):query['clinic']=str(profile.service.department.clinic_id)
    form=SlotFilterForm(query or None,actor=request.user)
    if followup:
        form.fields['day'].widget.attrs.update(min=dates['first'], max=dates['last'])
    rows = []
    profile = None
    status = ''
    message = ''
    searched = form.is_valid()
    query_failed = False
    if searched:
        data = form.cleaned_data
        service = data['service']
        profile = service.patient_presentation
        clinic_id = data['clinic'].pk if data['clinic'] else None
        dentist_id = data['dentist'].pk if data['dentist'] else None
        try:
            if followup:
                rows = report_followup.candidates(request.user, followup, clinic_id=clinic_id,
                    service_id=service.pk, day=data['day'], dentist_id=dentist_id)
            else:
                rows = public_options(request.user, clinic_id, data['day'], service.pk, dentist_id)
            status, message = availability_result(rows, service=service, day=data['day'], dentist_id=dentist_id)
            if followup and not rows:
                message = '建议日期内未查到可用时段，可查看窗口内其他日期或联系原门店。'
        except EXPECTED_ERRORS as exc:
            add_error(form, exc)
            query_failed = True
    rows.sort(key=lambda row: (row['start'], row['slot'].pk))
    by_doctor = {}
    if mode == 'doctor':
        for row in rows:
            dentist = row['slot'].dentist
            group = by_doctor.setdefault(dentist.pk, {'dentist': dentist, 'rows': []})
            group['rows'].append(row)
    return render(request, 'portal/slots.html', {
        'rows': rows, 'doctor_groups': by_doctor.values(), 'form': form, 'selected_profile': profile,
        'searched': searched, 'query_failed': query_failed, 'availability_status': status, 'availability_message': message,
        'mode': mode, 'date_url': _slots_url(query, 'date'), 'doctor_url': _slots_url(query, 'doctor'),
        'future_url': _slots_url(dict(query, day=''), mode),
        'confirm_filters': urlencode(dict({key: value for key, value in query.items() if key != 'service'}, by=mode)),
        'followup_fields': followup, 'followup_visit': followup_visit, 'followup_dates': dates,
        'followup_clinic': query.get('clinic'), 'followup_service': query.get('service'),
    })

@login_required(login_url="portal_login")
@never_cache
@sensitive_post_parameters('token', 'patient_request')
@require_http_methods(["GET","POST"])
def booking_preview(request):
    patient_access(request.user)
    slots_url = _slots_url(request.GET, request.GET.get('by'))
    from scheduling.service_content import positive_id
    followup_visit = positive_id(request.GET.get('followup_visit'))
    if request.method=="POST":
        wants_json = request.headers.get('Accept') == 'application/json'
        form=BookingConfirmationForm(request.POST)
        if form.is_valid():
            try: v=confirm_booking(actor=request.user,token=form.cleaned_data["token"],patient_request=form.cleaned_data['patient_request'],require_published_service=True)
            except EXPECTED_ERRORS as exc: add_error(form,exc)
            else:
                messages.success(request, '预约已确认。请核对到诊时间和门店。')
                if wants_json:
                    return booking_recovery.web_reply({'state': 'SAVED', 'visit_id': v.pk})
                return redirect("portal_visit",pk=v.pk)
        if wants_json:
            return booking_recovery.web_rejection(form)
        return render(request,"portal/confirm.html",{"form":form,"failed":True,"slots_url":slots_url,
            'followup_visit': followup_visit})
    try:
        from portal.service_catalogue import public_profiles
        from scheduling.service_content import positive_id
        selected=positive_id(request.GET.get('service',''))
        profile=next((p for p in public_profiles() if p.service_id==selected),None)
        if not profile:raise RuleError('请先选择已开放的预约服务。')
        from portal.service_catalogue import require_self_service
        require_self_service(selected,actor=request.user)
        start=parse_datetime(request.GET.get("start",""))
        if start is None or timezone.is_naive(start): raise RuleError("请选择有效时段。")
        slot,end,token=preview_booking(user=request.user,slot_id=int(request.GET.get("slot","0")),start=start,
            service_id=int(request.GET["service"]) if request.GET.get("service") else None,
            followup=report_followup.binding(request.GET))
    except (ValueError, *EXPECTED_ERRORS):
        messages.error(request,"该时段已变化，请重新选择。")
        return redirect(slots_url)
    return render(request,"portal/confirm.html",{"slot":slot,"start":start,"end":end,
        "service_label":profile.title,"selected_profile":profile,"slots_url":slots_url,'followup_visit': followup_visit,
        "form":BookingConfirmationForm(initial={"token":token})})

@login_required(login_url='portal_login')
@never_cache
@sensitive_post_parameters('proposal_token')
@require_POST
def booking_result(request):
    form = booking_recovery.BookingResultForm(request.POST)
    if not form.is_valid():
        return booking_recovery.web_rejection(form)
    try:
        with reporting_snapshot():
            data = booking_recovery.outcome(request.user, form.cleaned_data['kind'],
                form.cleaned_data['proposal_token'])
    except RuleError as exc:
        form.add_error(None, str(exc))
        return booking_recovery.web_rejection(form)
    return booking_recovery.web_reply(data)


@login_required(login_url="portal_login")
@require_GET
def visit(request,pk):
    from care.checkout import checkout_origin
    from portal.patient_guidance import guidance_for
    access=patient_access(request.user)
    v=get_object_or_404(access.scope(Visit.objects.select_related("clinic","dentist")),pk=pk)
    from portal.rescheduling import related_context
    from portal.patient_dashboard import needs_outcome_review
    from portal.visit_review import visit_review
    now = timezone.now()
    context = related_context(request.user, v)
    review = visit_review(v, actor=request.user, now=now)
    guidance = None
    if not access.delegated and ((v.status == 'SCHEDULED' and v.scheduled_start > now) or review['completed_at']):
        guidance = guidance_for(v, context['source_plan'], completed=bool(review['completed_at']))
    return render(request,"portal/visit.html",dict(context, visit=v, patient_guidance=guidance,
        checkout_origin=None if access.delegated else checkout_origin(v, request.GET.get('checkout_from')),
        review=review,
        examinations=examination_summaries(v, access),
        can_cancel=v.status=="SCHEDULED" and v.scheduled_start>now,
        needs_outcome_review=needs_outcome_review(v, now)))

@login_required(login_url="portal_login")
@never_cache
@require_GET
def examination(request, pk, order_id):
    from clinical.return_visits import patient_sources
    from scheduling.service_content import positive_id
    return_visit_id = None
    with reporting_snapshot():
        access = patient_access(request.user, self_only=True)
        visit = get_object_or_404(access.scope(Visit.objects.select_related('clinic__public_directory')), pk=pk)
        report = published_examination(visit, order_id, request.GET.get('revision'))
        report_clinic = visit.public_contact['name']
        report['followup'] = report_followup.projection(visit, report, request.user)
        candidate_id = positive_id(request.GET.get('from_visit'))
        if candidate_id:
            candidate = access.scope(Visit.objects.all()).filter(pk=candidate_id, clinic_id=visit.clinic_id).first()
            if candidate and any(row['source_visit_id'] == pk and row['report'] and
                                 row['report']['id'] == order_id and row['report']['revision'] == report['revision']
                                 for row in patient_sources(candidate, access)):
                return_visit_id = candidate.pk
    return render(request, 'portal/examination_report.html',
                  {'report': report, 'report_clinic': report_clinic, 'return_visit_id': return_visit_id})


@login_required(login_url='portal_login')
@never_cache
@require_GET
def examination_notices(request):
    result = report_notices.listing(request.user, request.GET.get('page'))
    return render(request, 'portal/report_notices.html', result)


@login_required(login_url='portal_login')
@never_cache
@require_POST
def examination_notice_read(request, pk):
    try:
        report_notices.mark_read(request.user, pk)
    except Http404:
        messages.info(request, '这条提醒已变化，请核对当前报告。')
    return redirect('portal_report_notices')

@login_required(login_url="portal_login")
@require_http_methods(["GET","POST"])
def cancel(request,pk):
    access=patient_access(request.user)
    v=get_object_or_404(access.scope(Visit.objects.select_related("clinic","dentist")),pk=pk)
    form=CancelForm(request.POST or None,initial={"expected_version":v.lock_version,"patient_authority":form_authority(request.user)})
    if request.method=="POST" and form.is_valid():
        try: cancel_booking(actor=request.user,visit_id=v.pk,expected_version=form.cleaned_data["expected_version"],reason=form.cleaned_data["reason"],authority=read_form_authority(request.user,form.cleaned_data.get("patient_authority")))
        except EXPECTED_ERRORS as exc: add_error(form,exc)
        else:
            messages.success(request,"本次预约已取消，历史记录仍保留。")
            return redirect("portal_visit",pk=v.pk)
    return render(request,"portal/cancel.html",{"visit":v,"form":form})

@login_required(login_url="portal_login")
@require_GET
def help_page(request):
    access=patient_access(request.user)
    own=access.scope(Visit.objects.all()).filter(pk=request.GET.get('visit')).select_related('clinic').first() if request.GET.get('visit','').isdigit() else None
    return render(request,"portal/help.html",{'help_visit':own})
