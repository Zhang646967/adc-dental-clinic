"""Verify the watch loop without requiring Linux's boot ID for portable cases."""
import io
import json
import os
from pathlib import Path
import signal
from tempfile import TemporaryDirectory
import threading
import time
from unittest.mock import Mock, call, patch

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import InterfaceError, OperationalError, ProgrammingError
from django.test import SimpleTestCase, override_settings

from adc_core.operations_store import PrivateStore
from notifications.management.commands import dispatch_notifications as worker


@override_settings(ADC_READ_ONLY=False)
class NotificationWorkerRetryTests(SimpleTestCase):
    def setUp(self):
        self.stdout = io.StringIO()
        self.folder = Path(self.enterContext(TemporaryDirectory())) / 'worker'
        self.clock = {'utc': 1_795_960_000.0, 'mono': 100.0, 'boot': '0' * 36}
        self.enterContext(patch('adc_core.operations.clock', return_value=self.clock))
        self.enterContext(patch.dict(os.environ, {
            'ADC_OPERATIONS_INSTANCE': 'adc_test_worker_retry',
            'ADC_WORKER_DIRECTORY': str(self.folder),
            'ADC_READ_ONLY': '0',
        }))
        self.dispatch = self.enterContext(patch.object(worker, 'dispatch_batch'))
        self.close = self.enterContext(patch.object(worker, 'close_old_connections'))
        self.archive = self.enterContext(patch('clinical.archive_generation.generate_batch'))
        self.copies = self.enterContext(patch('clinical.copy_generation.generate_batch'))
        threads = self.enterContext(patch.object(worker, 'threading', wraps=threading))
        threads.Event.return_value = Mock(spec=threading.Event)
        self.wait = threads.Event.return_value.wait

    def run_worker(self, *, watch=True):
        call_command(worker.Command(), watch=watch, interval=5, stdout=self.stdout)

    def heartbeat(self):
        return PrivateStore(self.folder).read('heartbeat.json')

    def test_six_transient_failures_recover_and_reset_backoff(self):
        errors = [OperationalError('private SQL parameters'), InterfaceError('private connection string')] * 3
        self.dispatch.side_effect = [*errors, [{'state': 'DELIVERED', 'delivered': 1}], errors[0]]

        def stop_after_next_failure(_seconds):
            if self.dispatch.call_count == 8:
                signal.raise_signal(signal.SIGINT)

        self.wait.side_effect = stop_after_next_failure
        self.run_worker()
        self.assertEqual(self.wait.call_args_list, [call(n) for n in (2, 4, 8, 16, 30, 30, 5, 2)])
        self.assertEqual(self.close.call_count, 16)  # Eight polls, seven retries, final cleanup.
        self.archive.assert_called_once_with(limit=1)
        self.copies.assert_called_once_with(limit=1)
        output = self.stdout.getvalue().splitlines()
        actual = [json.loads(line) for line in output if line.startswith('{')]
        failures = [row for row in actual if 'error_type' in row]
        self.assertEqual(failures, [{
            'error_type': type(error).__name__, 'consecutive_failures': count,
            'backoff_seconds': seconds,
        } for error, count, seconds in zip(errors + errors[:1], (1, 2, 3, 4, 5, 6, 1), (2, 4, 8, 16, 30, 30, 2))])
        self.assertEqual(actual[6]['outcomes']['DELIVERED'], 1)
        heartbeat = self.heartbeat()
        self.assertEqual(heartbeat['phase'], 'stopped')
        self.assertEqual(heartbeat['at']['boot'], self.clock['boot'])
        self.assertEqual(heartbeat['last_success'], self.clock)
        self.assertEqual(heartbeat['last_delivery'], self.clock)

    def test_sigterm_interrupts_an_active_backoff_wait(self):
        self.dispatch.side_effect = OperationalError('private connection string')
        idle = threading.Event()
        elapsed = []

        def interrupt_wait(_seconds):
            timer = threading.Timer(0.05, os.kill, args=(os.getpid(), signal.SIGTERM))
            started = time.monotonic()
            timer.start()
            try:
                idle.wait(2)
            finally:
                timer.cancel()
                timer.join()
                elapsed.append(time.monotonic() - started)

        previous = signal.getsignal(signal.SIGTERM)
        self.wait.side_effect = interrupt_wait
        self.run_worker()
        self.wait.assert_called_once_with(2)
        self.dispatch.assert_called_once()
        self.assertLess(elapsed[0], 1.5)
        self.assertEqual(signal.getsignal(signal.SIGTERM), previous)
        self.assertEqual(self.heartbeat()['phase'], 'stopped')
        self.assertIsNone(self.heartbeat()['last_success'])

    def test_nontransient_errors_propagate_without_waiting(self):
        for error in (ProgrammingError, RuntimeError, ImproperlyConfigured, TypeError, AttributeError):
            with self.subTest(error=error):
                self.dispatch.side_effect = error('private details')
                with self.assertRaises(error):
                    self.run_worker()
        self.wait.assert_not_called()
        self.assertEqual(self.stdout.getvalue(), '')

    def test_one_shot_keeps_explicit_failure_instead_of_retrying(self):
        self.dispatch.side_effect = OperationalError('private connection string')
        with self.assertRaises(CommandError) as error:
            self.run_worker(watch=False)
        self.assertNotIn('private connection string', str(error.exception))
        self.wait.assert_not_called()
        self.assertEqual(self.heartbeat()['phase'], 'failed')
        self.assertIsNone(self.heartbeat()['last_success'])
