import os
from celery import shared_task
from openpyxl import load_workbook
from django.conf import settings


@shared_task
def ingest_customer_data():
    """Ingest customer data from customer_data.xlsx into the database."""
    from .models import Customer

    # First check: If we already have customers, let's not run this again. 
    # It avoids duplicates and re-processing.
    if Customer.objects.exists():
        print("Customer data already ingested. Skipping.")
        return "Customer data already exists."

    filepath = os.path.join(settings.DATA_DIR, 'customer_data.xlsx')
    wb = load_workbook(filepath, read_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(min_row=2, values_only=True))
    customers = []

    for row in rows:
        # Columns: customer_id, first_name, last_name, phone_number,
        #          monthly_salary, approved_limit, current_debt
        customer_id = row[0]
        first_name = row[1] if row[1] else ''
        last_name = row[2] if row[2] else ''
        phone_number = row[3] if row[3] else 0
        monthly_salary = row[4] if row[4] else 0
        approved_limit = row[5] if row[5] else 0
        current_debt = row[6] if row[6] else 0.0

        customers.append(Customer(
            customer_id=customer_id,
            first_name=str(first_name).strip(),
            last_name=str(last_name).strip(),
            phone_number=int(phone_number),
            monthly_salary=int(monthly_salary),
            approved_limit=int(approved_limit),
            current_debt=float(current_debt),
        ))

    Customer.objects.bulk_create(customers, ignore_conflicts=True)
    
    # Reset the sequence for Customer ID
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT setval(pg_get_serial_sequence('customers', 'customer_id'), coalesce(max(customer_id), 1), max(customer_id) IS NOT null) FROM customers;")

    wb.close()

    msg = f"Successfully ingested {len(customers)} customers."
    print(msg)
    return msg


@shared_task
def ingest_loan_data():
    """Ingest loan data from loan_data.xlsx into the database."""
    from .models import Loan, Customer

    # Similar to customers, check if we've already done this.
    if Loan.objects.exists():
        print("Loan data already ingested. Skipping.")
        return "Loan data already exists."

    filepath = os.path.join(settings.DATA_DIR, 'loan_data.xlsx')
    wb = load_workbook(filepath, read_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(min_row=2, values_only=True))

    # We need to make sure the customer exists before we link a loan to them.
    # Pulling all IDs into a set for O(1) lookups is vastly faster than querying DB inside the loop.
    existing_customer_ids = set(
        Customer.objects.values_list('customer_id', flat=True)
    )

    loans = []
    skipped_count = 0

    for row in rows:
        # Columns: customer_id, loan_id, loan_amount, tenure,
        #          interest_rate, monthly_repayment, EMIs_paid_on_time,
        #          start_date, end_date
        customer_id = row[0]
        loan_id = row[1]

        if customer_id not in existing_customer_ids:
            # Can't link a loan to a ghost customer!
            skipped_count += 1
            continue

        loan_amount = row[2] if row[2] else 0
        tenure = row[3] if row[3] else 0
        interest_rate = row[4] if row[4] else 0
        monthly_repayment = row[5] if row[5] else 0
        emis_paid_on_time = row[6] if row[6] else 0
        start_date = row[7]
        end_date = row[8]

        loans.append(Loan(
            loan_id=loan_id,
            customer_id=customer_id,
            loan_amount=float(loan_amount),
            tenure=int(tenure),
            interest_rate=float(interest_rate),
            monthly_repayment=float(monthly_repayment),
            emis_paid_on_time=int(emis_paid_on_time),
            start_date=start_date,
            end_date=end_date,
        ))
    
    # Bulk create is much friendlier to the DB than creating one by one.
    Loan.objects.bulk_create(loans, ignore_conflicts=True)

    # Reset the sequence for Loan ID
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT setval(pg_get_serial_sequence('loans', 'loan_id'), coalesce(max(loan_id), 1), max(loan_id) IS NOT null) FROM loans;")

    wb.close()

    msg = f"Successfully ingested {len(loans)} loans. Skipped {skipped_count} (missing customer)."
    print(msg)
    return msg
