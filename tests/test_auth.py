from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APITestCase, APIClient
from rest_framework import status
from chatbookapp.models import Profile, OTP
from django.utils import timezone
from unittest.mock import patch
from datetime import timedelta
from django.contrib.auth.hashers import make_password

class AuthenticationTests(APITestCase):
    def setUp(self):
        self.client = APIClient()
        self.register_url = reverse('askpdf/api/auth/register/')  # Update with your actual URL name
        self.verify_otp_url = reverse('askpdf/api/auth/verify-otp/')  # Update with your actual URL name
        self.login_url = reverse('askpdf/api/auth/login/')  # Update with your actual URL name
        
        # Create a verified user for login tests
        self.verified_user = Profile.objects.create(
            username='verified_user',
            email='verified@test.com',
            password=make_password('password123'),
            is_verified=True
        )

    @patch('chatbookapp.auth.otp_send.send_otp_email')
    def test_registration_success(self, mock_send_email):
        """Test successful user registration"""
        mock_send_email.return_value = "Email sent successfully"
        
        data = {
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'testpass123'
        }
        
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('message', response.data)
        
        # Verify user was created but not verified
        user = Profile.objects.get(email='test@example.com')
        self.assertFalse(user.is_verified)
        
        # Verify OTP was created
        self.assertTrue(OTP.objects.filter(email='test@example.com').exists())

    def test_registration_missing_fields(self):
        """Test registration with missing required fields"""
        data = {
            'username': 'testuser',
            'email': ''  # Missing email
        }
        
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_registration_invalid_email(self):
        """Test registration with invalid email format"""
        data = {
            'username': 'testuser',
            'email': 'invalid-email',
            'password': 'testpass123'
        }
        
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    @patch('chatbookapp.auth.otp_send.resend_otp_email')
    def test_registration_existing_unverified_user(self, mock_resend_email):
        """Test registration attempt with existing unverified user"""
        mock_resend_email.return_value = "Email sent successfully"
        
        # Create unverified user
        Profile.objects.create(
            username='existing',
            email='existing@test.com',
            password=make_password('password123'),
            is_verified=False
        )
        
        data = {
            'username': 'existing',
            'email': 'existing@test.com',
            'password': 'password123'
        }
        
        response = self.client.post(self.register_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        mock_resend_email.assert_called_once()

    def test_verify_otp_success(self):
        """Test successful OTP verification"""
        user = Profile.objects.create(
            username='otpuser',
            email='otp@test.com',
            password=make_password('password123'),
            is_verified=False
        )
        
        otp = OTP.objects.create(
            email='otp@test.com',
            otp_code='1234',
            expires_at=timezone.now() + timedelta(minutes=5)
        )
        
        data = {
            'email': 'otp@test.com',
            'otp_code': '1234'
        }
        
        response = self.client.post(self.verify_otp_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        # Verify user is now verified
        user.refresh_from_db()
        self.assertTrue(user.is_verified)
        
        # Verify OTP was deleted
        self.assertFalse(OTP.objects.filter(email='otp@test.com').exists())

    def test_verify_otp_invalid(self):
        """Test OTP verification with invalid code"""
        data = {
            'email': 'otp@test.com',
            'otp_code': '9999'  # Invalid OTP
        }
        
        response = self.client.post(self.verify_otp_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_verify_otp_expired(self):
        """Test OTP verification with expired code"""
        OTP.objects.create(
            email='expired@test.com',
            otp_code='1234',
            expires_at=timezone.now() - timedelta(minutes=6)  # Expired
        )
        
        data = {
            'email': 'expired@test.com',
            'otp_code': '1234'
        }
        
        response = self.client.post(self.verify_otp_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_login_success(self):
        """Test successful login"""
        data = {
            'email': 'verified@test.com',
            'password': 'password123'
        }
        
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access_token', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('user', response.data)

    def test_login_unverified_user(self):
        """Test login attempt with unverified user"""
        unverified_user = Profile.objects.create(
            username='unverified',
            email='unverified@test.com',
            password=make_password('password123'),
            is_verified=False
        )
        
        data = {
            'email': 'unverified@test.com',
            'password': 'password123'
        }
        
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_login_invalid_credentials(self):
        """Test login with invalid credentials"""
        data = {
            'email': 'verified@test.com',
            'password': 'wrongpassword'
        }
        
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)

    def test_login_missing_fields(self):
        """Test login with missing required fields"""
        data = {
            'email': 'verified@test.com'
            # Missing password
        }
        
        response = self.client.post(self.login_url, data)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)