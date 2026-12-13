from unittest.mock import patch
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from .models import Workshop, Registration, generate_registration_id


@override_settings(STATUS_EMAIL_REQUIRED=False, CONFIRMATION_SESSION_REQUIRED=False,
                   SECURE_SSL_REDIRECT=False)
class PortalTests(TestCase):
    fixtures = ['demo.json']

    def setUp(self):
        self.home = reverse('myapp:home')
        self.register = reverse('myapp:register')
        self.status = reverse('myapp:registration_status')
        self.data = {'full_name': 'Fictional Applicant', 'email': 'fictional@example.com',
                     'phone': '0000000000', 'workshop': 3, 'message': 'Example message'}

    def test_catalog_and_search_pagination(self):
        response = self.client.get(self.home)
        self.assertEqual(len(response.context['page_obj']), 3)
        self.assertEqual(response.context['page_obj'].paginator.num_pages, 3)
        response = self.client.get(self.home, {'q': 'pYtHoN'})
        self.assertEqual(len(response.context['page_obj']), 3)
        self.assertEqual(response.context['page_obj'].paginator.count, 4)
        self.assertContains(response, 'q=pYtHoN&amp;page=2')
        response = self.client.get(self.home, {'q': 'pYtHoN', 'page': 2})
        self.assertEqual(len(response.context['page_obj']), 1)
        self.assertContains(response, 'value="pYtHoN"')
        self.assertContains(response, 'Page 2 of 2')
        self.assertContains(response, 'Previous')
        response = self.client.get(self.home, {'q': 'py101'})
        self.assertEqual(response.context['page_obj'].paginator.count, 1)
        self.assertContains(response, 'Python Fundamentals')
        self.assertContains(self.client.get(self.home, {'q': 'xyznotfound'}),
                            'No workshops match your search.')

    def test_detail_and_preselection(self):
        response = self.client.get(reverse('myapp:workshop_detail', args=[3]))
        self.assertContains(response, 'Python Web Development')
        self.assertContains(response, '/register/?workshop=3')
        response = self.client.get(self.register, {'workshop': 3})
        self.assertEqual(response.context['form'].initial['workshop'], 3)
        response = self.client.get(reverse('myapp:workshop_detail', args=[7]))
        self.assertContains(response, 'Registration for this workshop is closed.')
        self.assertNotContains(response, 'Apply for this workshop')
        self.assertEqual(self.client.get(reverse('myapp:workshop_detail', args=[9999])).status_code, 404)
        for invalid in ['abc', '99999', '7', '9'*100]:
            self.assertEqual(self.client.get(self.register, {'workshop': invalid}).status_code, 200)

    def test_invalid_form_preserves_data(self):
        before = Registration.objects.count()
        data = dict(self.data, email='invalid')
        response = self.client.post(self.register, data)
        form = response.context['form']
        self.assertIn('email', form.errors)
        self.assertEqual(str(form['workshop'].value()), '3')
        self.assertEqual(form['full_name'].value(), data['full_name'])
        self.assertEqual(form['phone'].value(), data['phone'])
        self.assertEqual(form['message'].value(), data['message'])
        self.assertEqual(Registration.objects.count(), before)
        response = self.client.post(self.register, {})
        self.assertTrue({'full_name', 'email', 'phone', 'workshop'}.issubset(response.context['form'].errors))

    def test_closed_workshop_rejected(self):
        response = self.client.get(self.register)
        self.assertNotIn(7, response.context['form'].fields['workshop'].queryset.values_list('pk', flat=True))
        before = Registration.objects.count()
        response = self.client.post(self.register, dict(self.data, workshop=7))
        self.assertContains(response, 'The selected workshop is closed or does not exist.')
        self.assertEqual(Registration.objects.count(), before)
        self.client.get(self.register, {'workshop': 3})
        Workshop.objects.filter(pk=3).update(registration_open=False)
        response = self.client.post(self.register, self.data)
        self.assertIn('workshop', response.context['form'].errors)
        for field in ['full_name', 'email', 'phone', 'message']:
            self.assertEqual(response.context['form'][field].value(), self.data[field])
        self.assertEqual(Registration.objects.count(), before)
        self.assertContains(self.client.get(self.register, {'workshop': 7}), 'Registration for this workshop is closed.')

    def test_registration_confirmation_refresh_and_tampering(self):
        before = Registration.objects.count()
        response = self.client.post(self.register, dict(self.data, status='confirmed', registration_id='REG-00000000'))
        self.assertEqual(response.status_code, 302)
        record = Registration.objects.get(email=self.data['email'])
        self.assertRegex(record.registration_id, r'^REG-[0-9A-F]{8}$')
        self.assertNotEqual(record.registration_id, 'REG-00000000')
        self.assertEqual(record.status, Registration.Status.PENDING)
        self.assertIsNotNone(record.submitted_at)
        self.assertEqual(record.workshop_id, 3)
        for _ in range(2):
            confirmation = self.client.get(response.url)
            self.assertContains(confirmation, record.registration_id)
            self.assertContains(confirmation, 'Pending')
            self.assertEqual(Registration.objects.count(), before+1)

    def test_id_generation_collision_and_database_uniqueness(self):
        with patch('myapp.models.secrets.token_hex', side_effect=['a7c9d2f1', 'ffffffff']):
            self.assertEqual(generate_registration_id(), 'REG-FFFFFFFF')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Registration.objects.create(registration_id='REG-A7C9D2F1', full_name='Another applicant',
                                        email='another@example.com', phone='000', workshop_id=1)
        with self.assertRaises(ProtectedError):
            Workshop.objects.get(pk=1).delete()

    def test_status_validation_and_closed_workshop_lookup(self):
        self.assertContains(self.client.post(self.status, {'registration_id': ''}), 'Enter your registration ID.')
        self.assertContains(self.client.post(self.status, {'registration_id': 'REG-XYZ'}), 'Use the format REG-')
        self.assertContains(self.client.post(self.status, {'registration_id': 'REG-00000000'}), 'No registration found')
        response = self.client.post(self.status, {'registration_id': 'reg-c9e1f4b3'})
        self.assertContains(response, 'REG-C9E1F4B3')
        self.assertContains(response, 'Cancelled')
        self.assertContains(response, 'Cybersecurity Foundations')
        self.assertNotContains(response, 'applicant3@example.com')
        self.assertNotContains(response, 'Demo Applicant Three')
        self.assertNotContains(response, '0000000003')
        self.assertIn('no-store', response.headers['Cache-Control'])

    def test_admin_status_update_and_inline(self):
        admin = get_user_model().objects.create_superuser('teststaff', 'staff@example.com', 'Test-Only-Password-321')
        self.client.force_login(admin)
        workshop = Workshop.objects.get(pk=1)
        response = self.client.get(reverse('admin:myapp_workshop_change', args=[workshop.pk]))
        self.assertContains(response, 'REG-A7C9D2F1')
        record = Registration.objects.get(registration_id='REG-A7C9D2F1')
        response = self.client.post(reverse('admin:myapp_registration_change', args=[record.pk]), {
            'full_name': record.full_name, 'email': record.email, 'phone': record.phone,
            'workshop': 7, 'message': record.message, 'status': 'confirmed', '_save': 'Save'})
        self.assertEqual(response.status_code, 302)
        record.refresh_from_db()
        self.assertEqual(record.status, 'confirmed')
        self.assertEqual(record.workshop_id, 1)
        self.assertContains(self.client.post(self.status, {'registration_id': record.registration_id.lower()}), 'Confirmed')


    def test_csrf_protection(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(self.register, self.data)
        self.assertEqual(response.status_code, 403)
        response = client.post(self.status, {'registration_id': 'REG-A7C9D2F1'})
        self.assertEqual(response.status_code, 403)

    def test_admin_requires_login(self):
        response = self.client.get(reverse('admin:index'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/admin/login/', response.url)

    @override_settings(STATUS_EMAIL_REQUIRED=True)
    def test_production_lookup_requires_matching_email(self):
        ref = {'registration_id': 'reg-c9e1f4b3'}
        response = self.client.post(self.status, ref)
        self.assertIn('email', response.context['form'].errors)
        response = self.client.post(self.status, dict(ref, email='wrong@example.com'))
        self.assertContains(response, 'No registration found with these details.')
        self.assertIsNone(response.context['registration'])
        response = self.client.post(self.status, dict(ref, email='APPLICANT3@example.com'))
        self.assertContains(response, 'Cancelled')
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertNotContains(response, 'Demo Applicant Three')

    @override_settings(CONFIRMATION_SESSION_REQUIRED=True)
    def test_production_confirmation_is_session_bound(self):
        response = self.client.post(self.register, self.data)
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(response.url), 'Registration received')
        self.assertContains(self.client.get(response.url), 'Pending')
        self.assertEqual(Client().get(response.url).status_code, 404)

    def test_registration_constraint_failure_is_handled(self):
        before = Registration.objects.count()
        with patch('myapp.views.RegistrationForm.save', side_effect=IntegrityError):
            response = self.client.post(self.register, self.data)
        self.assertContains(response, 'Registration could not be saved. Please try again.')
        self.assertEqual(Registration.objects.count(), before)

    def test_csrf_same_origin_admin_and_registration(self):
        self.assertEqual(settings.SECURE_REFERRER_POLICY, 'same-origin')
        client = Client(enforce_csrf_checks=True)
        user = get_user_model().objects.create_superuser('csrfstaff', password='Test-Only-Password-321')
        login_url = reverse('admin:login')
        response = client.get(login_url)
        self.assertEqual(response.headers['Referrer-Policy'], 'same-origin')
        response = client.post(login_url, {'username': user.username,
            'password': 'Test-Only-Password-321', 'next': reverse('admin:index'),
            'csrfmiddlewaretoken': client.cookies['csrftoken'].value}, HTTP_ORIGIN='http://testserver')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get(reverse('admin:index')).status_code, 200)
        client.get(self.register)
        data = dict(self.data, csrfmiddlewaretoken=client.cookies['csrftoken'].value)
        self.assertEqual(client.post(self.register, data, HTTP_ORIGIN='https://example.invalid').status_code, 403)
        self.assertEqual(client.post(self.register, data, HTTP_ORIGIN='http://testserver').status_code, 302)
        client.get(self.status)
        self.assertContains(client.post(self.status, {'registration_id': 'REG-A7C9D2F1',
            'csrfmiddlewaretoken': client.cookies['csrftoken'].value}, HTTP_ORIGIN='http://testserver'), 'Pending')

    def test_pulse_and_availability_filter(self):
        response = self.client.get(self.home)
        self.assertEqual(response.context['pulse'], {'total': 7, 'open': 6, 'closed': 1})
        response = self.client.get(self.home, {'availability': 'closed'})
        self.assertEqual([workshop.pk for workshop in response.context['page_obj'].object_list], [7])
        response = self.client.get(self.home, {'availability': 'open', 'q': 'python'})
        self.assertContains(response, 'q=python&amp;page=2&amp;availability=open')
        response = self.client.get(self.home, {'availability': 'open', 'q': 'python', 'page': 2})
        self.assertEqual(len(response.context['page_obj']), 1)

    def test_passport_status_and_schedule(self):
        old = Workshop.objects.get(pk=1).scheduled_date
        Workshop.objects.filter(pk=1).update(previous_scheduled_date=old, scheduled_date=old+timedelta(days=5))
        for ref, label in [('REG-A7C9D2F1', 'Pending'), ('REG-B8D0E3A2', 'Confirmed'), ('REG-C9E1F4B3', 'Cancelled')]:
            response = self.client.post(self.status, {'registration_id': ref})
            self.assertContains(response, 'Registration Passport')
            self.assertContains(response, label)
            self.assertContains(response, 'Print registration summary')
            if ref == 'REG-A7C9D2F1':
                self.assertContains(response, 'Previous date:')
        self.assertContains(self.client.get(reverse('myapp:workshop_detail', args=[1])), 'Schedule update')

    def _staff(self):
        user = get_user_model().objects.create_superuser('opsstaff', password='Test-Only-Password-321')
        self.client.force_login(user)
        return user

    def _action(self, model, action, ids, **extra):
        return self.client.post(reverse(f'admin:myapp_{model}_changelist'), {
            'action': action, '_selected_action': [str(pk) for pk in ids], **extra})

    def test_admin_bulk_availability(self):
        self._staff()
        self.assertEqual(self._action('workshop', 'close_registration', [1, 2]).status_code, 302)
        self.assertFalse(Workshop.objects.filter(pk__in=[1, 2], registration_open=True).exists())
        self.assertTrue(Workshop.objects.get(pk=3).registration_open)
        self.assertEqual(self._action('workshop', 'open_registration', [1, 2]).status_code, 302)
        self.assertEqual(Workshop.objects.filter(pk__in=[1, 2], registration_open=True).count(), 2)

    def test_admin_bulk_dates(self):
        self._staff()
        original = timezone.localdate() + timedelta(days=20)
        Workshop.objects.filter(pk__in=[1, 2]).update(scheduled_date=original)
        count = Registration.objects.count()
        response = self._action('workshop', 'extend_date', [1, 2])
        self.assertContains(response, 'Confirm date change')
        self.assertEqual(Workshop.objects.get(pk=1).scheduled_date, original)
        response = self._action('workshop', 'extend_date', [1, 2], confirm_shift='1', days='5')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Workshop.objects.filter(pk__in=[1, 2], scheduled_date=original+timedelta(days=5), previous_scheduled_date=original).count(), 2)
        response = self._action('workshop', 'advance_date', [1, 2], confirm_shift='1', days='3')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Workshop.objects.get(pk=1).scheduled_date, original+timedelta(days=2))
        self.assertEqual(Registration.objects.count(), count)
        self.assertEqual(Registration.objects.get(pk=1).status, 'pending')

    def test_invalid_date_shift_is_atomic(self):
        self._staff()
        today = timezone.localdate()
        Workshop.objects.filter(pk=1).update(scheduled_date=today+timedelta(days=10))
        Workshop.objects.filter(pk=2).update(scheduled_date=today)
        response = self._action('workshop', 'advance_date', [1, 2], confirm_shift='1', days='2')
        self.assertContains(response, 'No dates changed.')
        self.assertEqual(Workshop.objects.get(pk=1).scheduled_date, today+timedelta(days=10))
        self.assertEqual(Workshop.objects.get(pk=2).scheduled_date, today)
        response = self._action('workshop', 'extend_date', [1], confirm_shift='1', days='0')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Workshop.objects.get(pk=1).scheduled_date, today+timedelta(days=10))

    def test_bulk_status_actions(self):
        self._staff()
        for action, status in [('mark_confirmed', 'confirmed'), ('mark_cancelled', 'cancelled'), ('mark_pending', 'pending')]:
            self.assertEqual(self._action('registration', action, [1, 2]).status_code, 302)
            self.assertEqual(Registration.objects.filter(pk__in=[1, 2], status=status).count(), 2)
        self.assertEqual(Registration.objects.get(pk=3).status, 'cancelled')
        self.assertContains(self.client.post(self.status, {'registration_id': 'REG-A7C9D2F1'}), 'Pending')

    def test_operations_dashboard_respects_group_permissions(self):
        staff = get_user_model().objects.create_user('reviewer', password='Test-Only-Password-321', is_staff=True)
        group = Group.objects.create(name='Workshop Reviewers')
        group.permissions.add(Permission.objects.get(content_type__app_label='myapp', codename='view_workshop'))
        staff.groups.add(group)
        self.client.force_login(staff)
        response = self.client.get(reverse('admin:index'))
        self.assertContains(response, 'Operations snapshot')
        self.assertContains(response, 'View workshop schedules and availability')
        self.assertNotContains(response, 'Review pending applications')
        self.assertEqual(self.client.get(reverse('admin:myapp_registration_changelist')).status_code, 403)
        response = self.client.get(reverse('admin:myapp_workshop_changelist'))
        self.assertNotContains(response, 'Close registration for selected workshops')
        self._action('workshop', 'close_registration', [1])
        self.assertTrue(Workshop.objects.get(pk=1).registration_open)


    def test_yourworkshop_public_branding(self):
        response = self.client.get(self.home)
        for expected in ('YourWorkshop', 'Explore. Enroll. Excel.', 'yourworkshop-brand.jpg',
                         'yourworkshop-logo.png', 'favicon.svg', 'pinned-workshop'):
            self.assertContains(response, expected)
        self.assertEqual(len(response.context['page_obj']), 3)
        self.assertContains(self.client.post(self.status, {'registration_id': 'REG-A7C9D2F1'}),
                            'passport-brand')
        response = self.client.post(self.register, self.data)
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(response.url), 'passport-brand')

    def test_yourworkshop_admin_branding(self):
        login = self.client.get(reverse('admin:login'))
        self.assertContains(login, 'YourWorkshop')
        self.assertContains(login, 'yourworkshop-logo.png')
        self._staff()
        response = self.client.get(reverse('admin:index'))
        self.assertContains(response, 'YourWorkshop | Operations Desk')
        self.assertContains(response, 'Explore. Enroll. Excel.')

    def test_journey_has_no_stage_numbers(self):
        for ref, label in [('REG-A7C9D2F1', 'Pending'), ('REG-B8D0E3A2', 'Confirmed'),
                           ('REG-C9E1F4B3', 'Cancelled')]:
            with self.subTest(status=label):
                response = self.client.post(self.status, {'registration_id': ref})
                self.assertContains(response, 'Submitted')
                self.assertContains(response, label)
                self.assertNotContains(response, '1 · Submitted')
                self.assertNotContains(response, '2 · ' + label)
                self.assertContains(response, 'Current status, not a history of changes.')
                self.assertEqual(response.context['registration'].get_status_display(), label)

    def test_invalid_phone_format_preserves_data(self):
        before = Registration.objects.count()
        for phone in ['Djan', '017ABC45678', '123', '123@#$456', '', '1'*16, '++88012345678']:
            with self.subTest(phone=phone):
                response = self.client.post(self.register, dict(self.data, phone=phone))
                self.assertIn('phone', response.context['form'].errors)
                self.assertEqual(response.context['form']['full_name'].value(), self.data['full_name'])
                self.assertEqual(response.context['form']['email'].value(), self.data['email'])
                self.assertEqual(str(response.context['form']['workshop'].value()), '3')
                self.assertEqual(response.context['form']['message'].value(), self.data['message'])
                self.assertEqual(Registration.objects.count(), before)

    def test_valid_phone_formats(self):
        before = Registration.objects.count()
        for phone in ['01712345678', '+8801712345678', '+44 7700 900123', '1234567',
                      '123456789012345', '017-1234-5678']:
            with self.subTest(phone=phone):
                response = self.client.post(self.register, dict(self.data, phone=phone))
                self.assertEqual(response.status_code, 302)
                self.assertTrue(Registration.objects.filter(phone=phone, email=self.data['email']).exists())
        self.assertEqual(Registration.objects.count(), before+6)
        self.assertContains(self.client.get(self.register), 'data-phone-pattern')

    @override_settings(DEBUG=False)
    def test_branded_404(self):
        response = self.client.get(reverse('myapp:workshop_detail', args=[99999]))
        self.assertContains(response, 'Page not found', status_code=404)
        self.assertContains(response, 'YourWorkshop', status_code=404)
        self.assertContains(response, 'Explore available workshops', status_code=404)
        self.assertNotContains(response, 'No Workshop matches', status_code=404)
        self.assertTemplateUsed(response, '404.html')

    @override_settings(DEBUG=False)
    def test_branded_500(self):
        # Simulate an internal failure only inside the temporary test environment.
        with patch('myapp.views.Workshop.objects.aggregate', side_effect=RuntimeError('Private test failure')):
            response = Client(raise_request_exception=False).get(self.home)
        self.assertContains(response, 'Something went wrong', status_code=500)
        self.assertContains(response, 'YourWorkshop', status_code=500)
        self.assertNotContains(response, 'Private test failure', status_code=500)
        self.assertNotContains(response, 'Traceback', status_code=500)
        self.assertTemplateUsed(response, '500.html')

    def test_date_shift_boundaries(self):
        self._staff()
        original = timezone.localdate() + timedelta(days=400)
        record = Registration.objects.get(pk=1)
        for action, direction in [('extend_date', 1), ('advance_date', -1)]:
            Workshop.objects.filter(pk=1).update(scheduled_date=original, previous_scheduled_date=None)
            response = self._action('workshop', action, [1], confirm_shift='1', days='366')
            self.assertContains(response, 'Enter a number of days between 1 and 365.')
            self.assertEqual(Workshop.objects.get(pk=1).scheduled_date, original)
            self.assertEqual(self._action('workshop', action, [1], confirm_shift='1', days='365').status_code, 302)
            workshop = Workshop.objects.get(pk=1)
            self.assertEqual(workshop.scheduled_date, original+timedelta(days=365*direction))
            self.assertEqual(workshop.previous_scheduled_date, original)
        self.assertEqual(Registration.objects.get(pk=1).workshop_id, record.workshop_id)
        self.assertEqual(Registration.objects.get(pk=1).status, record.status)


class DeploymentConfigurationTests(TestCase):
    def test_hsts_configuration(self):
        import os
        import subprocess
        import sys
        from secrets import token_hex

        env = dict(os.environ, DJANGO_SECRET_KEY=token_hex(32), DJANGO_ALLOWED_HOSTS='localhost',
                   DJANGO_MODE='production', DJANGO_HSTS_SECONDS='3600',
                   DJANGO_HSTS_INCLUDE_SUBDOMAINS='false', DJANGO_HSTS_PRELOAD='false')
        command = [sys.executable, '-c', 'from myproject import settings as s; '
                   'print(s.DEBUG, s.SECURE_HSTS_SECONDS, s.SECURE_HSTS_INCLUDE_SUBDOMAINS, s.SECURE_HSTS_PRELOAD)']
        def result(**changes):
            return subprocess.run(command, env=dict(env, **changes), cwd=settings.BASE_DIR,
                                  capture_output=True, text=True, timeout=30)
        for changes, expected in [({}, 'False 3600 False False'),
            ({'DJANGO_HSTS_INCLUDE_SUBDOMAINS': 'true'}, 'False 3600 True False'),
            ({'DJANGO_HSTS_INCLUDE_SUBDOMAINS': 'true', 'DJANGO_HSTS_PRELOAD': 'true',
              'DJANGO_HSTS_SECONDS': '31536000'}, 'False 31536000 True True'),
            ({'DJANGO_MODE': 'development', 'DJANGO_HSTS_INCLUDE_SUBDOMAINS': 'true',
              'DJANGO_HSTS_PRELOAD': 'true'}, 'True 0 False False')]:
            with self.subTest(changes=changes):
                output = result(**changes)
                self.assertEqual(output.returncode, 0, output.stderr)
                self.assertEqual(output.stdout.strip(), expected)
        invalid = result(DJANGO_HSTS_PRELOAD='true')
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn('HSTS preload requires', invalid.stderr)


class OperatingModeTests(TestCase):
    def test_mode_settings(self):
        import os
        import subprocess
        import sys
        from secrets import token_hex

        command = [sys.executable, '-c', 'from myproject import settings as s; '
                   'print(s.DEBUG, s.SECURE_SSL_REDIRECT, s.SESSION_COOKIE_SECURE, '
                   's.CSRF_COOKIE_SECURE, s.SECURE_HSTS_SECONDS, '
                   's.STATUS_EMAIL_REQUIRED, s.CONFIRMATION_SESSION_REQUIRED)']
        env = dict(os.environ, DJANGO_SECRET_KEY=token_hex(32),
                   DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1,[::1]',
                   DJANGO_HSTS_SECONDS='3600', DJANGO_HSTS_INCLUDE_SUBDOMAINS='false',
                   DJANGO_HSTS_PRELOAD='false')
        for mode, expected in [
            ('assessment', 'False False False False 0 False False'),
            ('development', 'True False False False 0 False False'),
            ('production', 'False True True True 3600 True True'),
        ]:
            with self.subTest(mode=mode):
                result = subprocess.run(command, cwd=settings.BASE_DIR,
                                        env=dict(env, DJANGO_MODE=mode),
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout.strip(), expected)
        result = subprocess.run(command, cwd=settings.BASE_DIR,
                                env=dict(env, DJANGO_MODE='unknown'),
                                capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_MODE must be assessment, development or production', result.stderr)

    @override_settings(MODE='assessment', IS_PRODUCTION=False, DEBUG=False,
                       SECURE_SSL_REDIRECT=False)
    def test_assessment_static_assets(self):
        from django.core.management import get_commands, load_command_class
        from django.test import RequestFactory

        self.assertEqual(get_commands()['runserver'], 'myapp')
        command = load_command_class('myapp', 'runserver')
        command.addr = '127.0.0.1'
        handler = command.get_handler(use_static_handler=True, insecure_serving=False)
        for path in ('myapp/style.css', 'myapp/yourworkshop-logo.png',
                     'myapp/yourworkshop-brand.jpg', 'myapp/favicon.svg',
                     'myapp/portal.js', 'myapp/admin-brand.css', 'admin/css/base.css',
                     'admin/js/core.js'):
            with self.subTest(path=path):
                request = RequestFactory().get('/static/' + path)
                response = handler.get_response(request)
                try:
                    self.assertEqual(response.status_code, 200)
                    self.assertTrue(response.streaming)
                    self.assertTrue(b''.join(response.streaming_content))
                finally:
                    response.close()

    @override_settings(MODE='assessment', IS_PRODUCTION=False, DEBUG=False)
    def test_assessment_rejects_nonlocal_binding(self):
        from django.core.management.base import CommandError
        from myapp.management.commands.runserver import Command

        command = Command()
        command.addr = '0.0.0.0'
        with self.assertRaisesMessage(CommandError, 'localhost only'):
            command.get_handler(use_static_handler=True, insecure_serving=False)

    @override_settings(MODE='production', IS_PRODUCTION=True, DEBUG=False)
    def test_production_rejects_runserver(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError

        with self.assertRaisesMessage(CommandError, 'production application server'):
            call_command('runserver', use_reloader=False)

    @override_settings(MODE='development', IS_PRODUCTION=False, DEBUG=True,
                       SECURE_SSL_REDIRECT=False)
    def test_development_retains_detailed_404(self):
        response = self.client.get('/workshops/99999/')
        self.assertContains(response, 'DEBUG = True', status_code=404)
        self.assertTemplateNotUsed(response, '404.html')

    @override_settings(MODE='assessment', IS_PRODUCTION=False, DEBUG=False,
                       SECURE_SSL_REDIRECT=False, STATUS_EMAIL_REQUIRED=False,
                       CONFIRMATION_SESSION_REQUIRED=False)
    def test_assessment_404_and_id_only_lookup(self):
        for url in ('/workshops/99999/', '/register/success/REG-00000000/', '/unknown-page/'):
            response = self.client.get(url)
            self.assertContains(response, 'Page not found', status_code=404)
            self.assertContains(response, 'YourWorkshop', status_code=404)
            self.assertTemplateUsed(response, '404.html')
        response = self.client.get(reverse('myapp:registration_status'))
        self.assertNotIn('email', response.context['form'].fields)


@override_settings(DEBUG=False, MODE='assessment', IS_PRODUCTION=False,
                   SECURE_SSL_REDIRECT=False, CSRF_COOKIE_SECURE=False,
                   SESSION_COOKIE_SECURE=False, STATUS_EMAIL_REQUIRED=False,
                   CONFIRMATION_SESSION_REQUIRED=False, CSRF_TRUSTED_ORIGINS=[])
class ErrorHandlingTests(TestCase):
    fixtures = ['demo.json']

    def setUp(self):
        self.home = reverse('myapp:home')
        self.status = reverse('myapp:registration_status')
        self.reference = {'registration_id': 'REG-A7C9D2F1'}

    def test_branded_400(self):
        from django.core.exceptions import SuspiciousOperation
        with patch('myapp.views.Workshop.objects.aggregate',
                   side_effect=SuspiciousOperation('Private test detail')):
            response = self.client.get(self.home)
        self.assertContains(response, 'Bad request', status_code=400)
        self.assertContains(response, 'YourWorkshop', status_code=400)
        self.assertNotContains(response, 'Private test detail', status_code=400)
        self.assertTemplateUsed(response, '400.html')

    def test_branded_permission_denied(self):
        user = get_user_model().objects.create_user('restrictedstaff', is_staff=True)
        self.client.force_login(user)
        response = self.client.get(reverse('admin:myapp_registration_changelist'))
        self.assertContains(response, 'Access forbidden', status_code=403)
        self.assertContains(response, 'YourWorkshop', status_code=403)
        self.assertTemplateUsed(response, '403.html')

    def test_branded_405_preserves_allow(self):
        for url, method, allowed in [(self.home, 'post', {'GET', 'HEAD'}),
                                      (self.status, 'put', {'GET', 'POST'})]:
            response = getattr(self.client, method)(url)
            self.assertContains(response, 'Method not allowed', status_code=405)
            self.assertContains(response, 'YourWorkshop', status_code=405)
            self.assertTemplateUsed(response, '405.html')
            self.assertEqual(set(response.headers['Allow'].split(', ')), allowed)

    def test_csrf_rejections_are_branded(self):
        client = Client(enforce_csrf_checks=True)
        before = Registration.objects.count()
        client.get(self.status)
        token = client.cookies['csrftoken'].value
        for data, origin in [(self.reference, 'http://testserver'),
                             (dict(self.reference, csrfmiddlewaretoken='bad'), 'http://testserver'),
                             (dict(self.reference, csrfmiddlewaretoken=token), 'https://example.invalid')]:
            with self.subTest(origin=origin, token_present='csrfmiddlewaretoken' in data):
                response = client.post(self.status, data, HTTP_ORIGIN=origin)
                self.assertContains(response, 'Request could not be verified', status_code=403)
                self.assertContains(response, 'YourWorkshop', status_code=403)
                self.assertContains(response, f'href="{self.status}"', status_code=403)
                self.assertNotContains(response, self.reference['registration_id'], status_code=403)
                self.assertIn('no-store', response.headers['Cache-Control'])
                self.assertTemplateUsed(response, 'csrf_failure.html')
        self.assertEqual(Registration.objects.count(), before)

    def test_csrf_stale_form_after_login_and_fresh_retry(self):
        import re
        client = Client(enforce_csrf_checks=True)
        def form_token(response):
            return re.search(r'name="csrfmiddlewaretoken" value="([^\"]+)"',
                             response.content.decode()).group(1)
        old_token = form_token(client.get(self.status))
        old_secret = client.cookies['csrftoken'].value
        user = get_user_model().objects.create_superuser('rotationstaff', password='Test-Only-Password-321')
        login_url = reverse('admin:login')
        login_token = form_token(client.get(login_url))
        response = client.post(login_url, {'username': user.username,
            'password': 'Test-Only-Password-321', 'next': reverse('admin:index'),
            'csrfmiddlewaretoken': login_token}, HTTP_ORIGIN='http://testserver')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get(reverse('admin:index')).status_code, 200)
        self.assertNotEqual(client.cookies['csrftoken'].value, old_secret)
        response = client.post(self.status, dict(self.reference, csrfmiddlewaretoken=old_token),
                               HTTP_ORIGIN='http://testserver')
        self.assertContains(response, 'Open a fresh page', status_code=403)
        fresh_token = form_token(client.get(self.status))
        response = client.post(self.status, dict(self.reference, csrfmiddlewaretoken=fresh_token),
                               HTTP_ORIGIN='http://testserver')
        self.assertContains(response, 'Pending')
        self.assertContains(response, self.reference['registration_id'])

    @override_settings(DEBUG=True, MODE='development')
    def test_development_retains_csrf_diagnostics(self):
        response = Client(enforce_csrf_checks=True).post(self.status, self.reference)
        self.assertContains(response, 'CSRF verification failed', status_code=403)
        self.assertContains(response, 'Reason given for failure', status_code=403)
        self.assertTemplateNotUsed(response, 'csrf_failure.html')

    @override_settings(MODE='production', IS_PRODUCTION=True, SECURE_SSL_REDIRECT=True,
                       CSRF_COOKIE_SECURE=True, SESSION_COOKIE_SECURE=True,
                       STATUS_EMAIL_REQUIRED=True, CONFIRMATION_SESSION_REQUIRED=True)
    def test_production_csrf_and_405_branding(self):
        client = Client(enforce_csrf_checks=True)
        client.get(self.status, secure=True)
        response = client.post(self.status, self.reference, secure=True,
                               HTTP_ORIGIN='https://testserver')
        self.assertContains(response, 'Request could not be verified', status_code=403)
        self.assertTemplateUsed(response, 'csrf_failure.html')
        # Safe-method-only route; valid CSRF token lets the method check run.
        response = client.post(self.home, {'csrfmiddlewaretoken': client.cookies['csrftoken'].value},
                               secure=True, HTTP_ORIGIN='https://testserver')
        self.assertContains(response, 'Method not allowed', status_code=405)
        self.assertEqual(set(response.headers['Allow'].split(', ')), {'GET', 'HEAD'})
