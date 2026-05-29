import requests, json, sys
BASE_URL = "http://localhost:8000/api"

def login(user_id, password):
    r = requests.post(f"{BASE_URL}/auth/login", json={"user_id": user_id, "password": password})
    if r.status_code == 200:
        return r.json()["access_token"]
    else:
        print(f"Login failed for {user_id}: {r.status_code} {r.text}")
        return None

def get_accessible_states(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(f"{BASE_URL}/forecast/states/in", headers=headers)
    if r.status_code == 200:
        return [s["code"] for s in r.json()]
    else:
        print(f"States fetch failed: {r.status_code} {r.text}")
        return None

def test_role_based_visibility():
    print("\n--- Testing Role-Based State Visibility ---")
    # Super Admin credentials (assumed from env)
    super_admin_token = login("NVVN1234", "NVVN@Admin2024")
    if super_admin_token:
        states = get_accessible_states(super_admin_token)
        print(f"Super Admin sees states: {states}")
    # Admin (is_staff) - using same admin credentials for simplicity
    admin_token = super_admin_token
    if admin_token:
        states = get_accessible_states(admin_token)
        print(f"Admin sees states: {states}")
    # State User - create temporary state user (if possible) or use existing
    # Assuming a state user exists with ID 'state_user' and password 'State@123'
    user_token = login("state_user", "State@123")
    if user_token:
        states = get_accessible_states(user_token)
        print(f"State User sees states: {states}")

def test_inactive_login():
    print("\n--- Testing Inactive User Login Restriction ---")
    # Assuming an inactive user with ID 'inactive_user' and password 'Inactive@123'
    token = login("inactive_user", "Inactive@123")
    if token:
        print("ERROR: Inactive user was able to log in!")
    else:
        print("PASS: Inactive user could not log in as expected.")

def test_partial_update():
    print("\n--- Testing Partial Update Null Overwrite ---")
    # Login as admin
    token = login("NVVN1234", "NVVN@Admin2024")
    if not token:
        return
    headers = {"Authorization": f"Bearer {token}"}
    # Create a test user first
    user_data = {
        "user_id": "partialupd1",
        "email": "partial@example.com",
        "password": "Test@123456",
        "firstname": "Original",
        "lastname": "Name",
        "mobile_number": "1234567890"
    }
    r = requests.post(f"{BASE_URL}/admin/users/create", json=user_data, headers=headers)
    if r.status_code != 200:
        print(f"Failed to create test user: {r.status_code} {r.text}")
        return
    user_id = r.json()["id"]
    # Partial update: only change firstname, omit lastname (should stay unchanged)
    update_data = {"firstname": "Updated"}
    r = requests.put(f"{BASE_URL}/admin/users/update/{user_id}", json=update_data, headers=headers)
    if r.status_code != 200:
        print(f"Update failed: {r.status_code} {r.text}")
        return
    updated = r.json()
    print(f"After update, firstname: {updated.get('firstname')}, lastname: {updated.get('lastname')}")
    # Cleanup: delete user if API supports (not implemented here)

if __name__ == "__main__":
    test_role_based_visibility()
    test_inactive_login()
    test_partial_update()
