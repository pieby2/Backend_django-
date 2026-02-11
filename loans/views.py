from datetime import date
from dateutil.relativedelta import relativedelta

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Customer, Loan
from .serializers import (
    RegisterSerializer,
    CheckEligibilitySerializer,
    CreateLoanSerializer,
    LoanDetailSerializer,
    LoanListItemSerializer,
)
from .utils import (
    round_to_nearest_lakh,
    check_loan_eligibility,
    calculate_monthly_installment,
)


@api_view(['POST'])
def register(request):
    """
    Register a new customer.
    We calculate their approved credit limit based on their salary (36 * monthly income).
    """
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data
    
    # Simple rule: Approved limit is 36 times the monthly salary.
    # We round this to the nearest lakh to keep things clean.
    monthly_salary = data['monthly_income']
    calculated_limit = round_to_nearest_lakh(36 * monthly_salary)

    customer = Customer.objects.create(
        first_name=data['first_name'],
        last_name=data['last_name'],
        age=data['age'],
        phone_number=data['phone_number'],
        monthly_salary=monthly_salary,
        approved_limit=calculated_limit,
    )

    response_data = {
        'customer_id': customer.customer_id,
        'name': f"{customer.first_name} {customer.last_name}",
        'age': customer.age,
        'monthly_income': customer.monthly_salary,
        'approved_limit': customer.approved_limit,
        'phone_number': customer.phone_number,
    }
    
    # Success!
    return Response(response_data, status=status.HTTP_201_CREATED)


@api_view(['POST'])
def check_eligibility(request):
    """Check loan eligibility based on credit score."""
    serializer = CheckEligibilitySerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    approval, corrected_interest_rate, monthly_installment, tenure, error = (
        check_loan_eligibility(
            data['customer_id'],
            data['loan_amount'],
            data['interest_rate'],
            data['tenure'],
        )
    )

    if error:
        return Response(
            {'error': error},
            status=status.HTTP_404_NOT_FOUND,
        )

    response_data = {
        'customer_id': data['customer_id'],
        'approval': approval,
        'interest_rate': data['interest_rate'],
        'corrected_interest_rate': corrected_interest_rate,
        'tenure': tenure,
        'monthly_installment': monthly_installment,
    }
    return Response(response_data, status=status.HTTP_200_OK)


@api_view(['POST'])
def create_loan(request):
    """Process a new loan based on eligibility."""
    serializer = CreateLoanSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    data = serializer.validated_data

    approval, corrected_interest_rate, monthly_installment, tenure, error = (
        check_loan_eligibility(
            data['customer_id'],
            data['loan_amount'],
            data['interest_rate'],
            data['tenure'],
        )
    )

    if error:
        return Response(
            {
                'loan_id': None,
                'customer_id': data['customer_id'],
                'loan_approved': False,
                'message': error,
                'monthly_installment': 0,
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    # If the user isn't approved, we just return the analysis without creating the loan.
    if not approval:
        return Response(
            {
                'loan_id': None,
                'customer_id': data['customer_id'],
                'loan_approved': False,
                'message': 'Loan not approved based on credit eligibility criteria.',
                'monthly_installment': monthly_installment,
            },
            status=status.HTTP_200_OK,
        )

    # Looks good to go! Let's book the loan.
    start_date = date.today()
    end_date = start_date + relativedelta(months=tenure)

    loan = Loan.objects.create(
        customer_id=data['customer_id'],
        loan_amount=data['loan_amount'],
        tenure=tenure,
        interest_rate=corrected_interest_rate,
        monthly_repayment=monthly_installment,
        emis_paid_on_time=0,
        start_date=start_date,
        end_date=end_date,
    )

    return Response(
        {
            'loan_id': loan.loan_id,
            'customer_id': data['customer_id'],
            'loan_approved': True,
            'message': 'Loan approved successfully.',
            'monthly_installment': monthly_installment,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['GET'])
def view_loan(request, loan_id):
    """View loan details and customer details for a specific loan."""
    try:
        loan = Loan.objects.select_related('customer').get(loan_id=loan_id)
    except Loan.DoesNotExist:
        return Response(
            {'error': 'Loan not found.'},
            status=status.HTTP_404_NOT_FOUND,
        )

    serializer = LoanDetailSerializer(loan)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['GET'])
def view_loans(request, customer_id):
    """View all current loans for a customer."""
    if not Customer.objects.filter(customer_id=customer_id).exists():
        return Response(
            {'error': 'Customer not found.'},
            status=status.HTTP_404_NOT_FOUND,
        )

    loans = Loan.objects.filter(
        customer_id=customer_id,
        end_date__gte=date.today(),
    )

    # Calculate how many repayments are actually left for each loan
    # This is just tenure - emis_paid (but clearly can't be negative)
    loan_data = []
    for loan in loans:
        loan.repayments_left = max(0, loan.tenure - loan.emis_paid_on_time)
        loan_data.append(loan)

    serializer = LoanListItemSerializer(loan_data, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)
