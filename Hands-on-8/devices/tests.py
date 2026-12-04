from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .admin import DeviceAdmin
from .models import Device


class DeviceModelAdminTests(TestCase):
	def setUp(self):
		self.device = Device.objects.create(
			device_id='RTR-001', device_name='Core Router', device_type=Device.DeviceType.ROUTER,
			ip_address='10.0.0.1', location='Chennai',
		)

	def test_default_and_string(self):
		self.assertEqual(self.device.status, Device.Status.ONLINE)
		self.assertEqual(str(self.device), 'RTR-001 - Core Router')
		self.assertIsNotNone(self.device.created_at)

	def test_device_id_is_unique(self):
		with self.assertRaises(IntegrityError), transaction.atomic():
			Device.objects.create(device_id='RTR-001', device_name='Duplicate', device_type='Router', ip_address='10.0.0.2', location='Mumbai')

	def test_admin_registration_and_configuration(self):
		registered = admin.site._registry[Device]
		self.assertIsInstance(registered, DeviceAdmin)
		self.assertEqual(registered.ordering, ('device_id',))
		self.assertEqual(registered.list_filter, ('device_type', 'status'))
		self.assertEqual(registered.search_fields, ('device_id', 'device_name', 'ip_address'))


class DashboardInventoryTests(TestCase):
	def test_empty_dashboard_and_inventory(self):
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['totals'], {'total': 0, 'online': 0, 'offline': 0, 'locations': 0})
		self.assertContains(response, 'No devices registered')
		self.assertContains(response, reverse('admin:devices_device_add'))
		self.assertContains(self.client.get(reverse('devices:device_list')), 'No devices registered')

	def test_counts_search_and_combined_filters(self):
		Device.objects.create(device_id='RTR-01', device_name='Core Router', device_type='Router', ip_address='10.1.1.1', status='Online', location='Chennai')
		Device.objects.create(device_id='SW-02', device_name='Edge Switch', device_type='Switch', ip_address='10.1.1.2', status='Offline', location='Mumbai')
		response = self.client.get(reverse('devices:dashboard'))
		self.assertEqual(response.context['totals'], {'total': 2, 'online': 1, 'offline': 1, 'locations': 2})
		url = reverse('devices:device_list')
		for search in ('edge', 'SW-02', '10.1.1.2', 'mumbai'):
			response = self.client.get(url, {'search': search, 'device_type': 'Switch', 'status': 'Offline'})
			self.assertContains(response, 'SW-02')
			self.assertNotContains(response, 'RTR-01')
		self.assertContains(self.client.get(url, {'status': 'Online', 'device_type': 'Switch'}), 'No matching devices')
		self.assertEqual(self.client.get(reverse('admin:devices_device_add')).status_code, 302)


class SeedDevicesTests(TestCase):
	def test_seed_counts_and_repeatability(self):
		output = StringIO()
		call_command('seed_devices', stdout=output)
		call_command('seed_devices', stdout=output)
		self.assertIn('Created: 15; existing: 0; current total: 15', output.getvalue())
		self.assertIn('Created: 0; existing: 15; current total: 15', output.getvalue())
		self.assertEqual(Device.objects.filter(status='Online').count(), 11)
		self.assertEqual(Device.objects.filter(status='Offline').count(), 4)
		self.assertEqual(Device.objects.values('location').distinct().count(), 5)
		for device_type in ('Router', 'Switch', 'Server'):
			self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
		self.assertEqual(Device.objects.filter(location='Chennai').count(), 3)
		self.assertEqual(Device.objects.filter(device_name__icontains='router').count(), 5)

	def test_existing_records_are_not_overwritten(self):
		original = Device.objects.create(device_id='RTR-001', device_name='Learner device', device_type='Server', ip_address='192.168.10.1', status='Offline', location='Pune')
		Device.objects.create(device_id='CUSTOM-001', device_name='Other device', device_type='Switch', ip_address='192.168.10.2', location='Pune')
		output = StringIO()
		call_command('seed_devices', stdout=output)
		original.refresh_from_db()
		self.assertIn('Created: 14; existing: 1; current total: 16', output.getvalue())
		self.assertEqual((original.device_name, original.device_type, original.status, original.location), ('Learner device', 'Server', 'Offline', 'Pune'))
		self.assertTrue(Device.objects.filter(device_id='CUSTOM-001').exists())

	def test_admin_search_filter_and_add(self):
		call_command('seed_devices', stdout=StringIO())
		user = get_user_model().objects.create_superuser(username='test-admin', password='test-only-password')
		self.client.force_login(user)
		response = self.client.get(reverse('admin:devices_device_changelist'), {'q': 'RTR-002', 'status__exact': 'Offline', 'device_type__exact': 'Router'})
		self.assertContains(response, 'Bengaluru Edge Router')
		self.assertNotContains(response, 'Chennai Core Router')
		self.assertEqual(self.client.get(reverse('admin:devices_device_add')).status_code, 200)
		response = self.client.post(reverse('admin:devices_device_add'), {'device_id': 'TEST-001', 'device_name': 'Test Device', 'device_type': 'Router', 'ip_address': '10.8.4.1', 'status': 'Online', 'location': 'Chennai', '_save': 'Save'})
		self.assertEqual(response.status_code, 302)
		self.assertTrue(Device.objects.filter(device_id='TEST-001').exists())
