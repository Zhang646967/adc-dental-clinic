"""Run the browser-independent odontogram contract with a Django-rendered fixture."""
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
RENDER_DENTAL_CHART = """
import django
django.setup()
from django.template.loader import render_to_string
from clinical.templatetags.dental_chart_tags import QUADRANTS, STATUS, SURFACE_LABEL, quadrant
marks = {'36': {'missing', 'plan'}, '16': {'done', 'finding'}}
quadrants = [quadrant(number, name, marks) for number, name in QUADRANTS]
print(render_to_string('clinical/_odontogram.html', {
    'dentitions': [('PERMANENT', '恒牙列', quadrants[:4]), ('PRIMARY', '乳牙列', quadrants[4:])],
    'chart_editable': True, 'chart_structured': True, 'chart_text_annotation': True, 'chart_mode': 'MIXED',
    'legend': STATUS, 'surface_labels': SURFACE_LABEL,
}))
"""


class DentalChartChecks(unittest.TestCase):
    def test_dental_chart_geometry_and_interaction_contract(self):
        environment = dict(os.environ, DJANGO_SETTINGS_MODULE='config.settings.test',
                           DJANGO_SECRET_KEY='isolated-synthetic-odontogram-template-check-not-for-deployment',
                           POSTGRES_PASSWORD='isolated-template-placeholder', DB_HOST='127.0.0.1', DB_PORT='1')
        rendered = subprocess.run([sys.executable, '-c', RENDER_DENTAL_CHART], cwd=ROOT, env=environment,
                                  capture_output=True, encoding='utf-8', timeout=20)
        self.assertEqual(rendered.returncode, 0, rendered.stderr)
        result = subprocess.run(['node', 'checks/test_dental_chart_node.cjs', '--rendered'], cwd=ROOT,
                                input=rendered.stdout, capture_output=True, encoding='utf-8', timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
