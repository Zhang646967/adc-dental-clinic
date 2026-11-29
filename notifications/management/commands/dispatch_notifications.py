"""Process owned local queues and log only aggregate status."""
import json
import signal
import threading
import os
from contextlib import ExitStack
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, InterfaceError, OperationalError, ProgrammingError, close_old_connections
from notifications.dispatcher import dispatch_batch
from notifications.rules import bounded_batch
from adc_core.operations import Heartbeat, identity
from adc_core.operational_logging import emit_event


class StopWaiting(Exception):
    """Interrupt an idle wait without interrupting a database transaction."""


class Command(BaseCommand):
    help='派发已提交的站内通知，或生成已审核的归档和副本 PDF。'
    def add_arguments(self, parser):
        parser.add_argument('--batch-size',type=int,default=25)
        parser.add_argument('--watch',action='store_true')
        parser.add_argument('--interval',type=int,default=5)
        parser.add_argument('--role', choices=('notifications', 'pdf', 'all'), default='all')
    def handle(self,*args,**options):
        if settings.ADC_READ_ONLY:
            raise CommandError('只读模式拒绝后台通知写入。')
        try: bounded_batch(options['batch_size'])
        except ValueError as exc: raise CommandError(str(exc)) from None
        if not 2 <= options['interval'] <= 300:
            raise CommandError('轮询间隔限定为2到300秒。')
        if options['watch'] and threading.current_thread() is not threading.main_thread():
            raise CommandError('持续通知处理必须在独立进程的主线程中运行。')
        role = options['role']
        stopping = False
        waiting = False
        idle = threading.Event()
        failures = 0
        previous_handlers = {}
        heartbeat = None
        if os.environ.get('ADC_OPERATIONS_INSTANCE'):
            try:
                heartbeat = Heartbeat(os.environ.get('ADC_WORKER_DIRECTORY', '/app/operations/worker'),
                                      identity(), role=role)
            except (OSError, ValueError):
                # Optional diagnostics must not alter notification transactions.
                emit_event('operations.heartbeat_failed')
        def observed(phase, *, delivered=False):
            if heartbeat:
                try:
                    heartbeat.write(phase, delivered=delivered)
                except (OSError, ValueError):
                    emit_event('operations.heartbeat_failed')
        def request_stop(signum, frame):
            nonlocal stopping
            if not stopping:
                stopping = True
                # Wake only an idle wait. Event.set() could acquire a lock held
                # by the interrupted main thread inside Event.wait().
                if waiting:
                    raise StopWaiting
        def wait(seconds):
            nonlocal waiting
            try:
                try:
                    waiting = True
                    if not stopping:
                        idle.wait(seconds)
                finally:
                    waiting = False
            except StopWaiting:
                pass
        try:
            if options['watch']:
                for signum in (signal.SIGTERM, signal.SIGINT):
                    previous_handlers[signum] = signal.getsignal(signum)
                    signal.signal(signum, request_stop)
            # The legacy notification observation has one writer. PDF pulses
            # publish atomically without excluding workers from the same queue.
            with ExitStack() as lease:
                if heartbeat and role != 'pdf':
                    try:
                        lease.enter_context(heartbeat.store.lock('worker.lock'))
                    except BlockingIOError:
                        raise
                    except (OSError, ValueError):
                        heartbeat = None
                        emit_event('operations.heartbeat_failed')
                observed('starting')
                while not stopping:
                    observed('polling')
                    try:
                        close_old_connections()
                        results, pdf_results = [], []
                        if role != 'pdf':
                            results = dispatch_batch(options['batch_size'], should_stop=lambda: stopping)
                        if role == 'pdf' and not stopping:
                            from clinical.archive_generation import generate_batch
                            from clinical.copy_generation import generate_batch as generate_copies
                            pdf_results.extend(generate_batch(limit=options['batch_size'], should_stop=lambda: stopping))
                            if not stopping:
                                pdf_results.extend(generate_copies(limit=options['batch_size'], should_stop=lambda: stopping))
                        elif role == 'all':
                            # Preserve the combined legacy watch and one-shot behavior.
                            if options['watch'] and not stopping:
                                from clinical.archive_generation import generate_batch
                                generate_batch(limit=1)
                            if options['watch'] and not stopping:
                                from clinical.copy_generation import generate_batch as generate_copies
                                generate_copies(limit=1)
                    except (DatabaseError, InterfaceError, PermissionDenied, RuntimeError) as error:
                        if options['watch'] and isinstance(error, (OperationalError, InterfaceError)):
                            close_old_connections()
                            failures += 1
                            backoff = min(30, 2 ** min(failures, 5))
                            observed('failed')
                            self.stdout.write(json.dumps({
                                'error_type': 'OperationalError' if isinstance(error, OperationalError) else 'InterfaceError',
                                'consecutive_failures': failures,
                                'backoff_seconds': backoff,
                            }))
                            self.stdout.flush()
                            wait(backoff)
                            continue
                        observed('failed')
                        if isinstance(error, (InterfaceError, ProgrammingError, RuntimeError)):
                            raise
                        raise CommandError('队列处理停止：数据库或运行策略不可用；没有确认处理成功。') from None
                    failures = 0
                    observed('success', delivered=any(r['state']=='DELIVERED' and r['delivered'] for r in results))
                    if role == 'pdf':
                        failed = sum(row['state'] in ('FAILED', 'STALE') for row in pdf_results)
                        self.stdout.write(json.dumps({
                            'role': role, 'processed': len(pdf_results),
                            'published': sum(row['published'] for row in pdf_results), 'failed': failed,
                        }))
                    else:
                        counts = {s: sum(r['state']==s for r in results)
                                  for s in ('PENDING','DELIVERED','NO_RECIPIENTS','FAILED')}
                        self.stdout.write(json.dumps({'processed':len(results), 'outcomes':counts}))
                        failed = counts['FAILED'] + counts['PENDING']
                    if not options['watch']:
                        if failed:
                            raise CommandError('本轮存在失败或重试项，请核对队列状态。')
                        return
                    wait(options['interval'])
                observed('stopped')
                self.stdout.write('队列处理已停止。已提交状态保留，未提交事务由数据库回滚。')
        except BlockingIOError:
            raise CommandError('该实例已有通知心跳写入者；未启动第二个写入者。') from None
        except KeyboardInterrupt:
            self.stdout.write('队列处理已停止。已提交状态保留，未提交事务由数据库回滚。')
        finally:
            for signum, handler in previous_handlers.items():
                signal.signal(signum, handler)
            close_old_connections()
