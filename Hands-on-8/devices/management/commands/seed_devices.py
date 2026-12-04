from django.core.management.base import BaseCommand

from devices.models import Device


DEVICES = (
    ('RTR-001', 'Chennai Core Router', 'Router', '10.8.1.1', 'Online', 'Chennai'),
    ('RTR-002', 'Bengaluru Edge Router', 'Router', '10.8.1.2', 'Offline', 'Bengaluru'),
    ('RTR-003', 'Hyderabad Branch Router', 'Router', '10.8.1.3', 'Online', 'Hyderabad'),
    ('RTR-004', 'Coimbatore WAN Router', 'Router', '10.8.1.4', 'Online', 'Coimbatore'),
    ('RTR-005', 'Mumbai Gateway Router', 'Router', '10.8.1.5', 'Online', 'Mumbai'),
    ('SW-001', 'Chennai Core Switch', 'Switch', '10.8.2.1', 'Offline', 'Chennai'),
    ('SW-002', 'Bengaluru Access Switch', 'Switch', '10.8.2.2', 'Online', 'Bengaluru'),
    ('SW-003', 'Hyderabad Floor Switch', 'Switch', '10.8.2.3', 'Online', 'Hyderabad'),
    ('SW-004', 'Coimbatore Access Switch', 'Switch', '10.8.2.4', 'Offline', 'Coimbatore'),
    ('SW-005', 'Mumbai Distribution Switch', 'Switch', '10.8.2.5', 'Online', 'Mumbai'),
    ('SRV-001', 'Chennai Monitoring Server', 'Server', '10.8.3.1', 'Online', 'Chennai'),
    ('SRV-002', 'Bengaluru Backup Server', 'Server', '10.8.3.2', 'Offline', 'Bengaluru'),
    ('SRV-003', 'Hyderabad Application Server', 'Server', '10.8.3.3', 'Online', 'Hyderabad'),
    ('SRV-004', 'Coimbatore File Server', 'Server', '10.8.3.4', 'Online', 'Coimbatore'),
    ('SRV-005', 'Mumbai Database Server', 'Server', '10.8.3.5', 'Online', 'Mumbai'),
)


class Command(BaseCommand):
    help = 'Add the 15 NetPulse demonstration devices without changing existing devices.'

    def handle(self, *args, **options):
        created_count = 0
        for device_id, name, device_type, ip_address, status, location in DEVICES:
            _, created = Device.objects.get_or_create(
                device_id=device_id,
                defaults={
                    'device_name': name, 'device_type': device_type,
                    'ip_address': ip_address, 'status': status, 'location': location,
                },
            )
            created_count += int(created)
        self.stdout.write(f'Created: {created_count}; existing: {len(DEVICES) - created_count}; current total: {Device.objects.count()}')