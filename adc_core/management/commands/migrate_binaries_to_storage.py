"""Resume safely after interruption. Never remove private objects."""
from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, DatabaseError, connections, transaction
from django.views.decorators.debug import sensitive_variables

from adc_core.binary_storage import BINARY_MODELS, STORAGE_FIELDS, read_binary, reference_for
from adc_core.storage import StorageError, get_bytes


def _rows(spec, database):
    model = apps.get_model(spec.model)
    return model.objects.using(database).only(spec.field, *STORAGE_FIELDS, *((spec.digest_field,) if spec.digest_field else ()))


@sensitive_variables()
def _verify(row, spec):
    payload = read_binary(row)
    if not row.storage_key:
        if not payload and spec.may_be_empty:
            return False
        raise CommandError('尚有旧文件未迁移，未通过全量私有存储核验。')
    legacy = bytes(getattr(row, spec.field))
    if legacy and legacy != payload:
        raise CommandError('数据库内副本与私有存储文件不一致。')
    return True


def _require_owner(database):
    tables = [apps.get_model(spec.model)._meta.db_table for spec in BINARY_MODELS]
    with connections[database].cursor() as cursor:
        cursor.execute("""SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relname=ANY(%s) AND pg_has_role(c.relowner,'USAGE')""", [tables])
        if cursor.fetchone()[0] != len(tables):
            raise CommandError('请使用拥有六张对应表的数据库维护账号执行文件搬迁。')


class Command(BaseCommand):
    help = 'Copy and verify private binary evidence. Purge bytea only after the referenced objects verify.'

    def add_arguments(self, parser):
        parser.add_argument('--verify', action='store_true', help='Read and verify every referenced object and refuse unresolved legacy payloads.')
        parser.add_argument('--purge-legacy', action='store_true', help='Verify all objects and individually recheck each row before clearing its legacy bytes.')
        parser.add_argument('--database', default=DEFAULT_DB_ALIAS, choices=tuple(connections))

    def handle(self, *args, **options):
        database = options['database']
        purge = options['purge_legacy']
        verify = options['verify'] or purge
        change = not verify or purge
        if change:
            if settings.ADC_READ_ONLY:
                raise CommandError('当前只读配置不能修改文件保存方式。')
            _require_owner(database)
        if verify:
            verified = sum(
                _verify(row, spec)
                for spec in BINARY_MODELS for row in _rows(spec, database).order_by('pk').iterator(chunk_size=1)
            )
            moved = self._change(database, purge=True) if purge else 0
        else:
            moved = self._change(database, purge=False)
            verified = moved
        self.stdout.write(f'文件引用已核验 {verified} 项，数据表示已更新 {moved} 项。')

    @sensitive_variables()
    def _change(self, database, *, purge):
        changed = 0
        for spec in BINARY_MODELS:
            rows = _rows(spec, database)
            rows = rows.exclude(storage_key='') if purge else rows.filter(storage_key='')
            for pk in rows.order_by('pk').values_list('pk', flat=True).iterator(chunk_size=128):
                with transaction.atomic(using=database):
                    selected = rows.select_for_update().filter(pk=pk).first()
                    if selected is None:
                        continue
                    if purge:
                        if not getattr(selected, spec.field):
                            continue
                        _verify(selected, spec)
                        changed += rows.filter(pk=pk).update(**{spec.field: b''})
                    else:
                        payload = read_binary(selected)
                        if not payload:
                            continue
                        ref = reference_for(spec, payload)
                        if get_bytes(ref['storage_key'], ref['storage_sha256']) != payload:
                            raise CommandError('私有存储回读未通过，本条数据库记录未变更。')
                        changed += rows.filter(pk=pk).update(**ref)
        return changed

    def execute(self, *args, **options):
        try:
            return super().execute(*args, **options)
        except (StorageError, DatabaseError):
            raise CommandError('文件移动或校验失败，已完成的文件可安全复验。') from None
