from hashlib import sha256
from io import BytesIO
from pathlib import Path
import socket
import tempfile
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from adc_core import storage_s3
from adc_core.storage import StorageError, get_bytes, put_bytes


class LocalPrivateStorageTests(SimpleTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.objects = root / 'private'
        self.static = root / 'static'
        config = override_settings(ADC_OBJECT_STORAGE_ROOT=self.objects, ADC_OBJECT_STORAGE_BACKEND='local_private',
                                   STATIC_ROOT=self.static, STATICFILES_DIRS=[], MEDIA_ROOT='')
        config.enable()
        self.addCleanup(config.disable)

    def test_atomic_private_write_and_fail_closed_read(self):
        item = put_bytes('test-fixture', b'exact original', 'application/pdf')
        self.assertEqual(item.sha256, sha256(b'exact original').hexdigest())
        self.assertEqual(item.size_bytes, len(b'exact original'))
        self.assertEqual(get_bytes(item.storage_key, item.sha256), b'exact original')
        self.assertEqual(put_bytes('test-fixture', b'exact original', 'application/pdf'), item)
        file = self.objects / item.storage_key
        self.assertEqual(self.objects.stat().st_mode & 0o777, 0o700)
        self.assertEqual(file.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(file.stat().st_mode & 0o777, 0o600)
        file.write_bytes(b'tampered bytes')
        with self.assertRaises(StorageError):
            get_bytes(item.storage_key, item.sha256)
        with self.assertRaises(StorageError):
            put_bytes('test-fixture', b'exact original', 'application/pdf')
        file.unlink()
        with self.assertRaises(StorageError):
            get_bytes(item.storage_key, item.sha256)

    def test_path_and_mode_are_not_controlled_by_object_key(self):
        payload = b'exact bytes'
        digest = sha256(payload).hexdigest()
        for key in ('../' + digest, 'one/../../' + digest, '/one/' + digest):
            with self.subTest(key=key), self.assertRaises(StorageError):
                get_bytes(key, digest)
        self.objects.mkdir(mode=0o700)
        separate = self.objects.parent / 'separate'
        separate.mkdir(mode=0o700)
        (self.objects / 'valid').symlink_to(separate, target_is_directory=True)
        with self.assertRaises(StorageError):
            put_bytes('valid', payload, 'application/pdf')
        with override_settings(ADC_OBJECT_STORAGE_ROOT=self.static / 'unsafe'), self.assertRaises(StorageError):
            put_bytes('valid', payload, 'application/pdf')
        self.assertEqual(list(separate.iterdir()), [])


@override_settings(
    ADC_OBJECT_STORAGE_BACKEND='s3_compatible', ADC_OBJECT_STORAGE_ENDPOINT='https://objects.example.invalid',
    ADC_OBJECT_STORAGE_ALLOWED_HOSTS=('objects.example.invalid',), ADC_OBJECT_STORAGE_PRIVATE_CIDRS=(),
    ADC_OBJECT_STORAGE_BUCKET='clinic-objects', ADC_OBJECT_STORAGE_REGION='us-east-1',
    ADC_OBJECT_STORAGE_ACCESS_KEY='FIXTUREKEY', ADC_OBJECT_STORAGE_SECRET_KEY='synthetic-only-secret',
    ADC_OBJECT_STORAGE_SESSION_TOKEN='', ADC_OBJECT_STORAGE_CA_FILE='',
)
class PrivateS3Tests(SimpleTestCase):
    @staticmethod
    def address(ip):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, 443))]

    def test_aws_documented_signature_vector(self):
        headers = {
            'date': 'Fri, 24 May 2013 00:00:00 GMT',
            'host': 'examplebucket.s3.amazonaws.com',
            'x-amz-content-sha256': sha256(b'Welcome to Amazon S3.').hexdigest(),
            'x-amz-date': '20130524T000000Z',
            'x-amz-storage-class': 'REDUCED_REDUNDANCY',
        }
        signature = storage_s3._authorization(
            'PUT', '/test%24file.text', headers, headers['x-amz-content-sha256'],
            'AKIAIOSFODNN7EXAMPLE', 'wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY', 'us-east-1', headers['x-amz-date'])
        self.assertTrue(signature.endswith('98ad721746da40c64f1a55b78f14c238d841ea1380cd77a1b5971af0ece108bd'))

    def test_put_is_conditional_and_get_verifies_retained_bytes(self):
        payload = b'one isolated object'
        old = MagicMock(status=412)
        valid = MagicMock(status=200)
        valid.read = BytesIO(payload).read
        first, second = MagicMock(), MagicMock()
        first.getresponse.return_value.__enter__.return_value = old
        second.getresponse.return_value.__enter__.return_value = valid
        with (patch.object(storage_s3.socket, 'getaddrinfo', return_value=self.address('8.8.8.8')),
              patch.object(storage_s3, 'PinnedHTTPS', side_effect=[first, second]) as transport):
            ref = put_bytes('private', payload, 'application/pdf')
        self.assertEqual(ref.sha256, sha256(payload).hexdigest())
        arg = first.request.call_args
        self.assertEqual(arg.args, ('PUT', '/clinic-objects/' + ref.storage_key))
        self.assertEqual(arg.kwargs['headers']['if-none-match'], '*')
        self.assertNotIn('x-amz-acl', arg.kwargs['headers'])
        self.assertEqual(second.request.call_args.args[0], 'GET')
        self.assertEqual(str(transport.call_args.args[2]), '8.8.8.8')

    def test_private_network_requires_reviewed_cidr_and_cannot_target_metadata(self):
        payload = b'object'
        key = 'private/' + sha256(payload).hexdigest()
        for blocked in ('127.0.0.1', '169.254.169.254', '192.168.1.10'):
            with (self.subTest(ip=blocked), patch.object(storage_s3.socket, 'getaddrinfo', return_value=self.address(blocked)),
                  patch.object(storage_s3, 'PinnedHTTPS') as transport, self.assertRaises(StorageError)):
                get_bytes(key, key.split('/')[1])
            transport.assert_not_called()
        with (override_settings(ADC_OBJECT_STORAGE_PRIVATE_CIDRS=('192.168.1.0/24',)),
              patch.object(storage_s3.socket, 'getaddrinfo', return_value=self.address('192.168.1.10'))):
            self.assertEqual(str(storage_s3._origin()[2][0]), '192.168.1.10')
        with (override_settings(ADC_OBJECT_STORAGE_ENDPOINT='https://other.example.invalid'),
              patch.object(storage_s3.socket, 'getaddrinfo') as lookup, self.assertRaises(StorageError)):
            get_bytes(key, key.split('/')[1])
        lookup.assert_not_called()
