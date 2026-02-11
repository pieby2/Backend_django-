from datetime import date
from .models import Customer, Loan


def calculate_credit_score(customer):
    """
    Calculate a credit score (0-100) for a customer.
    
    The score is built from 4 components:
    1. Past loans paid on time (30%)
    2. Total number of loans taken (20%)
    3. Loan activity in the current year (25%)
    4. Approved loan limit usage (25%)
    
    If current outstanding loans exceed the approved limit, score drops to 0.
    """
    loans = Loan.objects.filter(customer=customer)

    # If the user has no history, we can't really judge them, so let's give them a default "okay" score.
    if not loans.exists():
        return 50

    # First things first: ensure they aren't already maxed out on their approved limit.
    # If they owe more than they are allowed, that's an immediate 0.
    current_loans = loans.filter(end_date__gte=date.today())
    total_current_debt = sum(loan.loan_amount for loan in current_loans)

    if total_current_debt > customer.approved_limit:
        return 0

    score = 0.0
    total_loans_count = loans.count()

    # --- Component 1: Payment History (30 points) ---
    # We want to reward customers who pay on time.
    total_tenure_months = 0
    total_on_time_emis = 0
    for loan in loans:
        total_tenure_months += loan.tenure
        total_on_time_emis += loan.emis_paid_on_time

    if total_tenure_months > 0:
        # Calculate percentage of on-time payments
        on_time_ratio = total_on_time_emis / total_tenure_months
        score += on_time_ratio * 30

    # --- Component 2: Loan Activity (20 points) ---
    # We don't want too many active loans, but having some history is good.
    if total_loans_count <= 3:
        # Few loans is safe
        score += 20
    elif total_loans_count <= 6:
        # Moderate activity
        score += 15
    elif total_loans_count <= 10:
        # Getting a bit high
        score += 10
    else:
        # Too many loans implies high risk
        score += 5

    # --- Component 3: Recent Activity (25 points) ---
    # Check how many loans they took out *this year*. Spikes in borrowing are risky.
    current_year = date.today().year
    loans_this_year = loans.filter(start_date__year=current_year).count()
    
    if loans_this_year == 0:
        score += 25
    elif loans_this_year <= 2:
        score += 15
    elif loans_this_year <= 4:
        score += 10
    else:
        score += 5

    # --- Component 4: Approved Limit Usage (25 points) ---
    # How much of their limit have they actually used?
    # High utilization might mean they are desperate for credit.
    overall_loan_volume = sum(loan.loan_amount for loan in loans)
    if customer.approved_limit > 0:
        utilization_ratio = overall_loan_volume / customer.approved_limit
        
        if utilization_ratio <= 0.3:
            # Under 30% utilization is excellent
            score += 25
        elif utilization_ratio <= 0.5:
            score += 20
        elif utilization_ratio <= 0.7:
            score += 15
        elif utilization_ratio <= 0.9:
            score += 10
        else:
            # Maxed out logic
            score += 5

    return round(score)


def calculate_monthly_installment(loan_amount, annual_interest_rate, tenure_months):
    """
    Calculate EMI using compound interest formula:
    EMI = P * r * (1+r)^n / ((1+r)^n - 1)
    where r = annual_rate / 12 / 100, n = tenure in months
    """
    if annual_interest_rate == 0:
        return round(loan_amount / tenure_months, 2) if tenure_months > 0 else 0

    # Basic compound interest setup
    # r is monthly rate, n is total months
    monthly_rate = annual_interest_rate / 12 / 100
    n = tenure_months

    # Formula: P * r * (1+r)^n / ((1+r)^n - 1)
    numerator = loan_amount * monthly_rate * ((1 + monthly_rate) ** n)
    denominator = ((1 + monthly_rate) ** n) - 1
    
    emi = numerator / denominator
    return round(emi, 2)


def round_to_nearest_lakh(amount):
    """Round an amount to the nearest lakh (100,000)."""
    return int(amount / 100000 + 0.5) * 100000


def check_loan_eligibility(customer_id, loan_amount, interest_rate, tenure):
    """
    Check loan eligibility based on credit score and return
    (approval, corrected_interest_rate, monthly_installment).
    """
    try:
        customer = Customer.objects.get(customer_id=customer_id)
    except Customer.DoesNotExist:
        return None, None, None, None, "Customer not found"

    credit_score = calculate_credit_score(customer)

    # Check if sum of current EMIs > 50% of monthly salary
    current_loans = Loan.objects.filter(
        customer=customer,
        end_date__gte=date.today()
    )
    total_current_emis = sum(loan.monthly_repayment for loan in current_loans)

    if total_current_emis > (customer.monthly_salary * 0.5):
        monthly_installment = calculate_monthly_installment(
            loan_amount, interest_rate, tenure
        )
        return False, interest_rate, monthly_installment, tenure, None

    # Determine approval and corrected interest rate based on credit score
    approval = False
    corrected_interest_rate = interest_rate

    if credit_score > 50:
        approval = True
    elif credit_score > 30:
        if interest_rate > 12:
            approval = True
        else:
            corrected_interest_rate = 12
            approval = True
    elif credit_score > 10:
        if interest_rate > 16:
            approval = True
        else:
            corrected_interest_rate = 16
            approval = True
    else:
        # credit_score <= 10 — don't approve
        approval = False

    monthly_installment = calculate_monthly_installment(
        loan_amount, corrected_interest_rate, tenure
    )

    return approval, corrected_interest_rate, monthly_installment, tenure, None
