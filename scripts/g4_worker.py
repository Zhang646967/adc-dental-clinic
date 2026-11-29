"""Start the selected worker role only on a writable production instance."""
import os
import subprocess
import sys

if os.environ.get('DJANGO_SETTINGS_MODULE') != 'config.settings.production':
    raise SystemExit('G4 worker requires runtime production settings.')
if os.environ.get('ADC_READ_ONLY', '1') != '0':
    print('Read-only G4 instance: worker stopped.')
    raise SystemExit(0)
role = os.environ.get('ADC_WORKER_ROLE', 'all')
if role not in ('notifications', 'pdf', 'all'):
    raise SystemExit('ADC_WORKER_ROLE must be notifications, pdf or all.')
subprocess.run([sys.executable, 'manage.py', 'check_runtime_role'], check=True)
subprocess.run([sys.executable, 'manage.py', 'migrate', '--check'], check=True)
os.execv(sys.executable, [sys.executable, 'manage.py', 'dispatch_notifications',
                       '--role', role, '--watch', '--interval', '5', '--batch-size', '25'])
