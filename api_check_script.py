import requests
import json
import time

BASE_URL = "http://localhost:8000"

def log(msg):
    print(f"[TEST] {msg}")

def test_register():
    log("Testing /register...")
    url = f"{BASE_URL}/register/"
    payload = {
        "first_name": "Test",
        "last_name": "User",
        "age": 25,
        "monthly_income": 50000,
        "phone_number": 9876543210
    }
    response = requests.post(url, json=payload)
    if response.status_code == 201:
        data = response.json()
        expected_limit = round(36 * 50000 / 100000) * 100000 # 1800000
        if data['approved_limit'] == expected_limit:
            log("PASS: /register")
            return data['customer_id']
        else:
            log(f"FAIL: /register - Incorrect approved limit. Expected {expected_limit}, got {data['approved_limit']}")
    else:
        log(f"FAIL: /register - Status {response.status_code}, Response: {response.text}")
    return None

def test_check_eligibility(customer_id):
    log("Testing /check-eligibility...")
    url = f"{BASE_URL}/check-eligibility/"
    
    # Case 1: High interest rate, decent tenure -> Should be approved
    payload = {
        "customer_id": customer_id,
        "loan_amount": 50000,
        "interest_rate": 15,
        "tenure": 12
    }
    response = requests.post(url, json=payload)
    if response.status_code == 200:
        data = response.json()
        if data['approval']:
            log("PASS: /check-eligibility (Approval)")
        else:
             log(f"FAIL: /check-eligibility (Approval) - Expected approval, got {data}")
    else:
        log(f"FAIL: /check-eligibility - Status {response.status_code}, Response: {response.text}")

def test_create_loan(customer_id):
    log("Testing /create-loan...")
    url = f"{BASE_URL}/create-loan/"
    payload = {
        "customer_id": customer_id,
        "loan_amount": 50000,
        "interest_rate": 15,
        "tenure": 12
    }
    response = requests.post(url, json=payload)
    if response.status_code == 201:
        data = response.json()
        if data['loan_approved'] and data['loan_id']:
            log("PASS: /create-loan")
            return data['loan_id']
        else:
            log(f"FAIL: /create-loan - Loan not approved or ID missing: {data}")
    else:
        log(f"FAIL: /create-loan - Status {response.status_code}, Response: {response.text}")
    return None

def test_view_loan(loan_id):
    log(f"Testing /view-loan/{loan_id}...")
    url = f"{BASE_URL}/view-loan/{loan_id}/"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        if data['loan_id'] == loan_id:
            log("PASS: /view-loan")
        else:
            log("FAIL: /view-loan - ID mismatch")
    else:
        log(f"FAIL: /view-loan - Status {response.status_code}, Response: {response.text}")

def test_view_loans(customer_id):
    log(f"Testing /view-loans/{customer_id}...")
    url = f"{BASE_URL}/view-loans/{customer_id}/"
    response = requests.get(url)
    if response.status_code == 200:
        data = response.json()
        if isinstance(data, list) and len(data) > 0:
            log("PASS: /view-loans")
        else:
            log("FAIL: /view-loans - Expected list with items")
    else:
        log(f"FAIL: /view-loans - Status {response.status_code}, Response: {response.text}")

if __name__ == "__main__":
    log("Waiting for service to be ready... (5s)")
    time.sleep(5) 
    
    # 1. Register
    customer_id = test_register()
    
    if customer_id:
        # 2. Check Eligibility
        test_check_eligibility(customer_id)
        
        # 3. Create Loan
        loan_id = test_create_loan(customer_id)
        
        if loan_id:
            # 4. View Loan
            test_view_loan(loan_id)
            
            # 5. View Loans
            test_view_loans(customer_id)
