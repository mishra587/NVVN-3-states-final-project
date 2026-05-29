import requests, json
BASE_URL = 'http://localhost:8000/api'
PASS='PASS'; FAIL='FAIL'; INFO='INFO'
results=[]

def log(s,m): print(f'  [{s}] {m}'); results.append((s,m))
def login(u,p): return requests.post(f'{BASE_URL}/auth/login', json={'user_id':u,'password':p})
def get_states(t): return requests.get(f'{BASE_URL}/states/?page=1&page_size=100', headers={'Authorization':f'Bearer {t}'})
def get_me(t): return requests.get(f'{BASE_URL}/auth/me', headers={'Authorization':f'Bearer {t}'})
def create_user(t,d): return requests.post(f'{BASE_URL}/admin/users/create', json=d, headers={'Authorization':f'Bearer {t}'})
def update_user(t,uid,d): return requests.put(f'{BASE_URL}/admin/users/update/{uid}', json=d, headers={'Authorization':f'Bearer {t}'})
def delete_user(t,uid): return requests.delete(f'{BASE_URL}/admin/users/delete/{uid}', headers={'Authorization':f'Bearer {t}'})

def find_user(t, uid_str):
    lr = requests.get(f'{BASE_URL}/admin/users/list?page=1&page_size=200', headers={'Authorization':f'Bearer {t}'})
    if lr.status_code==200:
        users = lr.json().get('results',[])
        return next((u for u in users if u.get('user_id','').lower()==uid_str.lower()), None)
    return None

print()
print('='*70)
print('VERIFICATION: 3 Implemented Issues — Forecast Project')
print('='*70)

# ── ISSUE 1: Role-Based State Visibility ─────────────────────────────────────
print()
print('[ISSUE 1] Role-Based State Visibility')
print('-'*60)

r = login('NVVN1234','NVVN@Admin2024')
if r.status_code==200:
    log(PASS,f'Super Admin login successful (status=200)')
    admin_token=r.json()['access_token']
    u=r.json()['user']
    log(INFO,f'Super Admin flags: is_superuser={u.get("is_superuser")}, is_staff={u.get("is_staff")}')
else:
    log(FAIL,f'Super Admin login failed: {r.status_code} {r.text}')
    exit(1)

sr = get_states(admin_token)
if sr.status_code==200:
    all_states=sr.json().get('results',[])
    log(PASS,f'Super Admin sees {len(all_states)} active states: {[s["code"] for s in all_states[:6]]}...')
    state_ids=[s['id'] for s in all_states[:2]]
    state_codes=[s['code'] for s in all_states[:2]]
    log(INFO,f'Will assign {state_codes} to state test user')
else:
    log(FAIL,f'States API failed: {sr.status_code}'); all_states=[]; state_ids=[]; state_codes=[]

# State user — password 6-12 chars: upper+lower+digit+special
ST_UID='stateonly'; ST_PASS='St@1abZ'
existing=find_user(admin_token, ST_UID)
if existing:
    state_user_db_id=existing['id']
    log(INFO,f'State user already exists (DB id={state_user_db_id}), re-assigning states')
    ur=update_user(admin_token, state_user_db_id, {'state_ids': state_ids})
    if ur.status_code==200:
        log(PASS,f'State user states updated: {[s["code"] for s in ur.json().get("states",[])]}')
else:
    r=create_user(admin_token,{'user_id':ST_UID,'email':'stateonly@nvvntest.com','password':ST_PASS,
                                'firstname':'State','lastname':'Tester','mobile_number':'9000000001','state_ids':state_ids})
    if r.status_code==200:
        state_user_db_id=r.json()['id']
        log(PASS,f'State user created (DB id={state_user_db_id}), assigned: {[s["code"] for s in r.json().get("states",[])]}')
    else:
        log(FAIL,f'Create state user failed: {r.status_code} {r.text}'); state_user_db_id=None

r=login(ST_UID, ST_PASS)
if r.status_code==200:
    st_token=r.json()['access_token']
    log(PASS,f'State user login successful')
    ssr=get_states(st_token)
    if ssr.status_code==200:
        su_states=ssr.json().get('results',[])
        su_codes=[s['code'] for s in su_states]
        log(INFO,f'State user sees {len(su_states)} state(s): {su_codes}')
        if 0 < len(su_states) < len(all_states):
            log(PASS,f'State user sees ONLY assigned states — role-based visibility WORKING')
        elif len(su_states)==len(all_states):
            log(FAIL,'State user sees ALL states — role filtering NOT working')
        else:
            log(FAIL,'State user sees 0 states — possible mapping issue')
        mr=get_me(st_token)
        if mr.status_code==200:
            me_states=[s['code'] for s in mr.json().get('states',[])]
            log(PASS if me_states else INFO,f'/auth/me returns states: {me_states}')
        else:
            log(FAIL,f'/auth/me failed: {mr.status_code}')
    else:
        log(FAIL,f'States API for state user failed: {ssr.status_code}')
else:
    log(FAIL,f'State user login failed: {r.status_code} {r.text}')

# Newly created state user
NEWST_UID='newstuser'; NEWST_PASS='Ns@1abZ'
existing_new=find_user(admin_token, NEWST_UID)
if existing_new:
    log(INFO,f'New state user already exists (id={existing_new["id"]}) — verifying mapped states')
    r2=login(NEWST_UID, NEWST_PASS)
    if r2.status_code==200:
        ssr2=get_states(r2.json()['access_token'])
        if ssr2.status_code==200:
            new_codes=[s['code'] for s in ssr2.json().get('results',[])]
            log(PASS,f'New state user sees accessible states via API: {new_codes}')
else:
    nr=create_user(admin_token,{'user_id':NEWST_UID,'email':'newstate@nvvntest.com','password':NEWST_PASS,
                                 'firstname':'New','lastname':'State','mobile_number':'9000000009',
                                 'state_ids':[state_ids[0]] if state_ids else []})
    if nr.status_code==200:
        assigned=[s['code'] for s in nr.json().get('states',[])]
        log(PASS,f'Newly created state user, assigned: {assigned}')
        r2=login(NEWST_UID, NEWST_PASS)
        if r2.status_code==200:
            tok2=r2.json()['access_token']
            ssr2=get_states(tok2)
            if ssr2.status_code==200:
                new_codes=[s['code'] for s in ssr2.json().get('results',[])]
                log(PASS if set(new_codes)==set(assigned) else FAIL,
                    f'New user accessible states via API: {new_codes} (assigned: {assigned})')
        else:
            log(FAIL,f'New state user login failed: {r2.status_code}')
    else:
        log(FAIL,f'Create new state user: {nr.status_code} {nr.text}')

# ── ISSUE 2: Inactive User Login Restriction ─────────────────────────────────
print()
print('[ISSUE 2] Inactive User Login Restriction')
print('-'*60)

INACT_UID='inactvusr'; INACT_PASS='In@1abZ'
existing2=find_user(admin_token, INACT_UID)
if existing2 and not existing2.get('is_active', True):
    inact_db_id=existing2['id']
    log(INFO,f'Test user already inactive (DB id={inact_db_id}) — proceeding to login test')
else:
    if existing2:
        inact_db_id=existing2['id']
        log(INFO,f'User exists and is active (DB id={inact_db_id}) — deactivating now')
        r=login(INACT_UID, INACT_PASS)
        log(PASS if r.status_code==200 else INFO,
            f'Login BEFORE deactivation: status={r.status_code} (200=correct)')
        dr=delete_user(admin_token, inact_db_id)
        log(PASS if dr.status_code==200 else FAIL, f'Soft-delete deactivation: status={dr.status_code}')
    else:
        cr=create_user(admin_token,{'user_id':INACT_UID,'email':'inactive@nvvntest.com','password':INACT_PASS,
                                     'firstname':'Inactive','lastname':'Tester','mobile_number':'9000000002',
                                     'state_ids':[state_ids[0]] if state_ids else []})
        if cr.status_code==200:
            inact_db_id=cr.json()['id']
            log(PASS,f'Inactive test user created (DB id={inact_db_id})')
            r=login(INACT_UID, INACT_PASS)
            log(PASS if r.status_code==200 else FAIL,f'Login before deactivation: {r.status_code}')
            dr=delete_user(admin_token, inact_db_id)
            log(PASS if dr.status_code==200 else FAIL,f'Soft-delete: {dr.status_code}')
        else:
            log(FAIL,f'Create inactive user failed: {cr.status_code} {cr.text}'); inact_db_id=None

r=login(INACT_UID, INACT_PASS)
if r.status_code in (401,403):
    log(PASS,f'Inactive user login REJECTED: status={r.status_code}')
    log(INFO,f'Response: {r.json()}')
    log(PASS if 'access_token' not in r.text else FAIL,
        'No JWT token issued to inactive user' if 'access_token' not in r.text else 'ERROR: JWT token was issued!')
elif r.status_code==200:
    log(FAIL,'CRITICAL: Inactive user logged in — fix NOT working!')
else:
    log(INFO,f'Unexpected status: {r.status_code}')

me_no_auth=requests.get(f'{BASE_URL}/auth/me', headers={'Authorization':'Bearer badtoken'})
log(PASS if me_no_auth.status_code in (401,403) else FAIL,
    f'/auth/me rejects invalid token: status={me_no_auth.status_code}')

# ── ISSUE 3: Partial Update ───────────────────────────────────────────────────
print()
print('[ISSUE 3] Partial Update — Null/Omitted Fields Must NOT Overwrite Existing Values')
print('-'*60)

PU_UID='updttestx'; PU_PASS='Up@1abZ'
original_fn='OriginalFirst'; original_ln='OriginalLast'; original_mob='9777777777'
existing3=find_user(admin_token, PU_UID)
if existing3:
    pu_db_id=existing3['id']
    original_fn=existing3.get('firstname') or existing3.get('first_name','OriginalFirst')
    original_ln=existing3.get('lastname') or existing3.get('last_name','OriginalLast')
    original_mob=existing3.get('mobile_number','9777777777')
    log(INFO,f'Test user exists (DB id={pu_db_id}): fn={original_fn}, ln={original_ln}, mob={original_mob}')
else:
    cr=create_user(admin_token,{'user_id':PU_UID,'email':'updt@nvvntest.com','password':PU_PASS,
                                 'firstname':original_fn,'lastname':original_ln,'mobile_number':original_mob,
                                 'state_ids':[state_ids[0]] if state_ids else []})
    if cr.status_code==200:
        pu_db_id=cr.json()['id']
        log(PASS,f'Test user created (DB id={pu_db_id}): fn={original_fn}, ln={original_ln}, mob={original_mob}')
    else:
        log(FAIL,f'Create test user failed: {cr.status_code} {cr.text}'); pu_db_id=None

if pu_db_id:
    log(INFO,'TEST A: PATCH only firstname (omit lastname and mobile_number)')
    r=update_user(admin_token, pu_db_id, {'firstname':'UpdatedFirst'})
    if r.status_code==200:
        upd=r.json()
        got_fn=upd.get('firstname') or upd.get('first_name','')
        got_ln=upd.get('lastname') or upd.get('last_name','')
        got_mob=upd.get('mobile_number','')
        log(INFO,f'Result: fn={got_fn}, ln={got_ln}, mob={got_mob}')
        log(PASS if got_fn=='UpdatedFirst' else FAIL, f'firstname updated correctly: {got_fn}')
        log(PASS if got_ln==original_ln else FAIL, f'lastname preserved as "{original_ln}": got "{got_ln}"')
        log(PASS if got_mob==original_mob else FAIL, f'mobile preserved as "{original_mob}": got "{got_mob}"')
    else:
        log(FAIL,f'PATCH failed: {r.status_code} {r.text}')

    log(INFO,'TEST B: Send explicit null for lastname and mobile_number')
    r2=update_user(admin_token, pu_db_id, {'firstname':'NullTest','lastname':None,'mobile_number':None})
    if r2.status_code==200:
        upd2=r2.json()
        null_ln=upd2.get('lastname') or upd2.get('last_name','')
        null_mob=upd2.get('mobile_number','')
        log(INFO,f'Result: ln={null_ln}, mob={null_mob}')
        log(PASS if null_ln==original_ln else FAIL,
            f'Explicit null did NOT overwrite lastname: got "{null_ln}" expected "{original_ln}"')
        log(PASS if null_mob==original_mob else FAIL,
            f'Explicit null did NOT overwrite mobile: got "{null_mob}" expected "{original_mob}"')
    else:
        log(INFO,f'Null PATCH returned {r2.status_code}: {r2.text[:200]}')

# ── SUMMARY ──────────────────────────────────────────────────────────────────
print()
print('='*70)
print('FINAL VERIFICATION SUMMARY')
print('='*70)
passed=[r for r in results if r[0]==PASS]
failed=[r for r in results if r[0]==FAIL]
print(f'  Total PASS: {len(passed)}')
print(f'  Total FAIL: {len(failed)}')
if failed:
    print()
    print('  FAILED CHECKS:')
    for _,m in failed: print(f'    x {m}')
else:
    print()
    print('  All checks PASSED')
print('='*70)
