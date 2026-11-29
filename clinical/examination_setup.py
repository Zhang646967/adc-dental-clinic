from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import RoleAssignment, UserAccount
from accounts.policies import require_writable
from care.audit import emit
from clinical.authority import professional_scope, require_reviewer
from clinical.examination_models import ExaminationDuty, ExaminationProject
from scheduling.resource_models import BookingService


def change_site_project_mode(operator, project, mode):
    """Shared state transition for the controlled site command and Web console."""
    if project.operating_mode == mode:
        return
    project.operating_mode = mode
    project.operating_revision += 1
    project.save(update_fields=['operating_mode', 'operating_revision'])
    if mode == ExaminationProject.Mode.SUSPENDED:
        duties = project.examinationduty_set.select_for_update().filter(is_active=True).order_by('pk')
        for duty in duties:
            duty.is_active = False
            duty.save(update_fields=['is_active'])
            emit(operator, 'EXAMINATION_DUTY_REVOKED', duty, summary={'kind': duty.kind})
        emit(operator, 'EXAMINATION_PROJECT_SUSPENDED', project)
    else:
        emit(operator, 'EXAMINATION_PROJECT_RESUMED', project)


class ProjectCommand(BaseCommand):
    site = False

    def add_arguments(self, parser):
        if not self.site:
            parser.add_argument('--synthetic-only', action='store_true', required=True)
        parser.add_argument('--operator', required=True)
        parser.add_argument('--service', type=int, required=True)
        parser.add_argument('--code', required=True)
        actions = parser.add_subparsers(dest='action', required=True)
        provision = actions.add_parser('provision')
        provision.add_argument('--name', required=True)
        provision.add_argument('--examiner', required=True)
        provision.add_argument('--reviewer', required=True)
        if self.site:
            actions.add_parser('suspend')
        revoke = actions.add_parser('revoke')
        revoke.add_argument('--user', required=True)
        revoke.add_argument('--duty', choices=ExaminationDuty.Kind.values, required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        if settings.ADC_READ_ONLY or self.site == settings.ADC_CLINICAL_SYNTHETIC:
            raise CommandError('请核对当前实例的运行范围及写入权限。')
        mode = ExaminationProject.Mode.SITE if self.site else ExaminationProject.Mode.REHEARSAL
        code = options['code'].strip()
        if not 1 <= len(code) <= 40:
            raise CommandError('项目代码长度须为 1 至 40 字符。')
        names = [options['operator']]
        provision = options['action'] == 'provision'
        if provision:
            names.extend([options['examiner'], options['reviewer']])
        elif options['action'] == 'revoke':
            names.append(options['user'])
        users = {user.username: user for user in UserAccount.objects.select_for_update()
                 .filter(username__in=names).order_by('pk')}
        if len(users) != len(names):
            raise CommandError('请使用不同且已存在的技术、检查和审核账号。')
        operator = users[options['operator']]
        require_writable(operator)
        if not RoleAssignment.objects.select_for_update().filter(user=operator, role='SYSADMIN',
                scope_kind='TECHNICAL', is_active=True).first():
            raise CommandError('需要有效的技术管理身份。')
        service = BookingService.objects.select_for_update(of=('self',)).select_related(
            'department__clinic').filter(pk=options['service']).first()
        if not service:
            raise CommandError('找不到指定的本店预约服务。')

        projects = ExaminationProject.objects.select_for_update().filter(service=service, code=code)
        project = projects.first()
        site_modes = (ExaminationProject.Mode.SITE, ExaminationProject.Mode.SUSPENDED)
        if project and ((project.operating_mode in site_modes) != self.site):
            raise CommandError('已有项目属于其他运行范围，请使用本服务下独立的项目代码。')
        if provision:
            name = options['name'].strip()
            if not 1 <= len(name) <= 100 or not (service.is_active and service.department.is_active and service.department.clinic.is_active):
                raise CommandError('请填写有效项目名称，并核对预约服务处于开放状态。')
            examiner, reviewer = users[options['examiner']], users[options['reviewer']]
            clinic_id = service.department.clinic_id
            try:
                professional_scope(examiner.pk, clinic_id, service.pk, 'RECORD', lock=True)
                require_reviewer(reviewer, clinic_id, lock=True)
                professional_scope(reviewer.pk, clinic_id, service.pk, 'READ', lock=True)
            except PermissionDenied as exc:
                raise CommandError(str(exc)) from exc
            if project is None:
                project = ExaminationProject.objects.create(service=service, code=code, name=name, operating_mode=mode)
                emit(operator, 'EXAMINATION_PROJECT_PROVISIONED', project, summary={'mode': mode})
            elif not project.is_active or project.name != name:
                raise CommandError('现有项目名称或启用状态不同，请核对项目代码。')
            elif project.operating_mode == ExaminationProject.Mode.SUSPENDED:
                change_site_project_mode(operator, project, mode)
            for user, kind in [(examiner, ExaminationDuty.Kind.EXECUTE), (reviewer, ExaminationDuty.Kind.REVIEW)]:
                duty, added = ExaminationDuty.objects.select_for_update().get_or_create(project=project, user=user, kind=kind)
                if duty.valid_until is not None:
                    raise CommandError('现有职责按期限管理，请通过门店专项职责核对，不得通过命令覆盖。')
                if not duty.is_active:
                    duty.is_active = True
                    duty.save(update_fields=['is_active'])
                    added = True
                if added:
                    emit(operator, 'EXAMINATION_DUTY_PROVISIONED', duty, summary={'kind': kind})
            self.stdout.write(f'已核对检查项目 #{project.pk} 的职责。')
        elif options['action'] == 'suspend':
            if project is None:
                raise CommandError('当前服务下找不到这个检查项目。')
            change_site_project_mode(operator, project, ExaminationProject.Mode.SUSPENDED)
            self.stdout.write(f'检查项目 #{project.pk} 已暂停。')
        else:
            duty = ExaminationDuty.objects.select_for_update().filter(project=project,
                user=users[options['user']], kind=options['duty'], is_active=True).first()
            if duty:
                duty.is_active = False
                duty.save(update_fields=['is_active'])
                emit(operator, 'EXAMINATION_DUTY_REVOKED', duty, summary={'kind': duty.kind})
            self.stdout.write('已核对检查职责的撤销状态。')
