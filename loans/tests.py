from datetime import date, timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Customer, Loan
from .utils import (
    calculate_credit_score,
    calculate_monthly_installment,
    round_to_nearest_lakh,
)


class UtilsTestCase(TestCase):
    """Tests for credit score, EMI calculation, and rounding logic."""

    def setUp(self):
        self.customer = Customer.objects.create(
            first_name='Test',
            last_name='User',
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
        )

    def test_round_to_nearest_lakh(self):
        self.assertEqual(round_to_nearest_lakh(1850000), 1900000)
        self.assertEqual(round_to_nearest_lakh(1840000), 1800000)
        self.assertEqual(round_to_nearest_lakh(1800000), 1800000)
        self.assertEqual(round_to_nearest_lakh(50000), 100000)

    def test_emi_calculation_basic(self):
        # 10 lakh loan, 10% interest, 12 months
        emi = calculate_monthly_installment(1000000, 10, 12)
        self.assertGreater(emi, 0)
        # EMI should be roughly 87916 for this combo
        self.assertAlmostEqual(emi, 87915.89, delta=1)

    def test_emi_calculation_zero_interest(self):
        emi = calculate_monthly_installment(120000, 0, 12)
        self.assertEqual(emi, 10000.0)

    def test_credit_score_no_history(self):
        score = calculate_credit_score(self.customer)
        self.assertEqual(score, 50)

    def test_credit_score_exceeds_limit(self):
        # Create a current loan exceeding approved limit
        Loan.objects.create(
            customer=self.customer,
            loan_amount=2000000,
            tenure=24,
            interest_rate=10,
            monthly_repayment=92634,
            emis_paid_on_time=6,
            start_date=date.today() - timedelta(days=180),
            end_date=date.today() + timedelta(days=365),
        )
        score = calculate_credit_score(self.customer)
        self.assertEqual(score, 0)

    def test_credit_score_good_history(self):
        # Past loan, fully paid on time
        Loan.objects.create(
            customer=self.customer,
            loan_amount=100000,
            tenure=12,
            interest_rate=10,
            monthly_repayment=8792,
            emis_paid_on_time=12,
            start_date=date(2023, 1, 1),
            end_date=date(2023, 12, 31),
        )
        score = calculate_credit_score(self.customer)
        self.assertGreater(score, 50)


class RegisterAPITestCase(TestCase):
    """Tests for the /api/register/ endpoint."""

    def setUp(self):
        self.client = APIClient()

    def test_register_success(self):
        response = self.client.post('/api/register/', {
            'first_name': 'Alice',
            'last_name': 'Smith',
            'age': 28,
            'monthly_income': 50000,
            'phone_number': 9876543210,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['name'], 'Alice Smith')
        self.assertEqual(data['approved_limit'], 1800000)
        self.assertIn('customer_id', data)

    def test_register_missing_fields(self):
        response = self.client.post('/api/register/', {
            'first_name': 'Alice',
        }, format='json')
        self.assertEqual(response.status_code, 400)

    def test_register_approved_limit_rounding(self):
        # 45000 * 36 = 1,620,000 -> rounds to 1,600,000
        response = self.client.post('/api/register/', {
            'first_name': 'Bob',
            'last_name': 'Jones',
            'age': 35,
            'monthly_income': 45000,
            'phone_number': 9876543211,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['approved_limit'], 1600000)


class CheckEligibilityAPITestCase(TestCase):
    """Tests for the /api/check-eligibility/ endpoint."""

    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            first_name='Test',
            last_name='Customer',
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
        )

    def test_check_eligibility_new_customer(self):
        response = self.client.post('/api/check-eligibility/', {
            'customer_id': self.customer.customer_id,
            'loan_amount': 500000,
            'interest_rate': 15,
            'tenure': 24,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('approval', data)
        self.assertIn('monthly_installment', data)

    def test_check_eligibility_nonexistent_customer(self):
        response = self.client.post('/api/check-eligibility/', {
            'customer_id': 99999,
            'loan_amount': 500000,
            'interest_rate': 15,
            'tenure': 24,
        }, format='json')
        self.assertEqual(response.status_code, 404)


class CreateLoanAPITestCase(TestCase):
    """Tests for the /api/create-loan/ endpoint."""

    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            first_name='Test',
            last_name='Customer',
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
        )

    def test_create_loan_approved(self):
        response = self.client.post('/api/create-loan/', {
            'customer_id': self.customer.customer_id,
            'loan_amount': 100000,
            'interest_rate': 15,
            'tenure': 12,
        }, format='json')
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data['loan_approved'])
        self.assertIsNotNone(data['loan_id'])

    def test_create_loan_customer_not_found(self):
        response = self.client.post('/api/create-loan/', {
            'customer_id': 99999,
            'loan_amount': 100000,
            'interest_rate': 15,
            'tenure': 12,
        }, format='json')
        self.assertEqual(response.status_code, 404)


class ViewLoanAPITestCase(TestCase):
    """Tests for the /api/view-loan/ and /api/view-loans/ endpoints."""

    def setUp(self):
        self.client = APIClient()
        self.customer = Customer.objects.create(
            first_name='Test',
            last_name='Customer',
            age=30,
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
        )
        self.loan = Loan.objects.create(
            customer=self.customer,
            loan_amount=500000,
            tenure=24,
            interest_rate=12,
            monthly_repayment=23536.74,
            emis_paid_on_time=6,
            start_date=date.today() - timedelta(days=180),
            end_date=date.today() + timedelta(days=365),
        )

    def test_view_loan_success(self):
        response = self.client.get(f'/api/view-loan/{self.loan.loan_id}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['loan_id'], self.loan.loan_id)
        self.assertIn('customer', data)
        self.assertEqual(data['customer']['first_name'], 'Test')

    def test_view_loan_not_found(self):
        response = self.client.get('/api/view-loan/99999/')
        self.assertEqual(response.status_code, 404)

    def test_view_loans_by_customer(self):
        response = self.client.get(
            f'/api/view-loans/{self.customer.customer_id}/'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['loan_id'], self.loan.loan_id)
        self.assertIn('repayments_left', data[0])

    def test_view_loans_customer_not_found(self):
        response = self.client.get('/api/view-loans/99999/')
        self.assertEqual(response.status_code, 404)
