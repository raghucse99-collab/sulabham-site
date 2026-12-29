begin;
select plan(60);

-- Seed two synthetic auth identities and one product/asset to exercise RLS.
insert into auth.users (id, aud, role, email, encrypted_password, email_confirmed_at, raw_app_meta_data, raw_user_meta_data, created_at, updated_at)
values
 ('10000000-0000-4000-8000-000000000001','authenticated','authenticated','student-a-test@sulabham.invalid','',now(),'{}'::jsonb,'{}'::jsonb,now(),now()),
 ('10000000-0000-4000-8000-000000000002','authenticated','authenticated','student-b-test@sulabham.invalid','',now(),'{}'::jsonb,'{}'::jsonb,now(),now())
on conflict (id) do nothing;

insert into public.products (id,sku,slug,title,product_type,active)
values ('20000000-0000-4000-8000-000000000001','RLS-TEST','rls-test-course','RLS Test Course','course',true)
on conflict (id) do nothing;

insert into public.products (id,sku,slug,title,product_type,active)
values
 ('20000000-0000-4000-8000-000000000002','RLS-EXP','rls-expired','RLS Expired Test','course',true),
 ('20000000-0000-4000-8000-000000000003','RLS-REV','rls-revoked','RLS Revoked Test','course',true),
 ('20000000-0000-4000-8000-000000000004','RLS-FUT','rls-future','RLS Future Test','course',true)
on conflict (id) do nothing;

insert into public.products (id,sku,slug,title,product_type,active)
values ('20000000-0000-4000-8000-000000000005','RLS-INACTIVE','rls-inactive','RLS Inactive Test','course',false)
on conflict (id) do nothing;

insert into public.entitlements (user_id,product_id,status,starts_at,ends_at)
values
 ('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000002','active',now()-interval '2 days',now()-interval '1 day'),
 ('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000003','revoked',now()-interval '2 days',null),
 ('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000004','active',now()+interval '1 day',null)
on conflict do nothing;

insert into public.entitlements (user_id,product_id,status,starts_at)
values
 ('10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','active',now()),
 ('10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000001','active',now())
on conflict do nothing;

insert into public.product_assets (id,product_id,title,object_path,file_name)
values ('30000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','RLS Test PDF','test/rls-test.pdf','rls-test.pdf')
on conflict (id) do nothing;

insert into public.product_prices (id,product_id,amount_paise,currency,active)
values ('40000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001',49900,'INR',true)
on conflict (id) do nothing;

insert into public.product_prices (id,product_id,amount_paise,currency,active)
values ('40000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000001',99900,'INR',false)
on conflict (id) do nothing;

insert into public.orders (id,user_id,product_id,price_id,status,amount_paise,currency,idempotency_key)
values
 ('50000000-0000-4000-8000-000000000001','10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','paid',49900,'INR','rls-test-order-a'),
 ('50000000-0000-4000-8000-000000000002','10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','paid',49900,'INR','rls-test-order-b')
on conflict (id) do nothing;

insert into public.payments (id,order_id,gateway,gateway_payment_id,amount_paise,currency,status,captured_at)
values
 ('60000000-0000-4000-8000-000000000001','50000000-0000-4000-8000-000000000001','manual','rls-test-payment-a',49900,'INR','captured',now()),
 ('60000000-0000-4000-8000-000000000002','50000000-0000-4000-8000-000000000002','manual','rls-test-payment-b',49900,'INR','captured',now())
on conflict (id) do nothing;


select ok((select relrowsecurity from pg_class where oid='public.profiles'::regclass), 'profiles has RLS');
select ok((select relrowsecurity from pg_class where oid='public.products'::regclass), 'products has RLS');
select ok((select relrowsecurity from pg_class where oid='public.orders'::regclass), 'orders has RLS');
select ok((select relrowsecurity from pg_class where oid='public.payments'::regclass), 'payments has RLS');
select ok((select relrowsecurity from pg_class where oid='public.entitlements'::regclass), 'entitlements has RLS');
select ok((select relrowsecurity from pg_class where oid='public.access_codes'::regclass), 'access_codes has RLS');

select ok((select relrowsecurity from pg_class where oid='public.user_roles'::regclass), 'user_roles has RLS');
select ok((select relrowsecurity from pg_class where oid='public.product_prices'::regclass), 'product_prices has RLS');
select ok((select relrowsecurity from pg_class where oid='public.payment_events'::regclass), 'payment_events has RLS');
select ok((select relrowsecurity from pg_class where oid='public.access_code_batches'::regclass), 'access_code_batches has RLS');
select ok((select relrowsecurity from pg_class where oid='public.code_redemption_attempts'::regclass), 'code_redemption_attempts has RLS');
select ok((select relrowsecurity from pg_class where oid='public.audit_logs'::regclass), 'audit_logs has RLS');
select ok(not has_function_privilege('anon','public.grant_entitlement_from_verified_payment(uuid,text,text,text,integer,text,text)','EXECUTE'), 'anon cannot grant payment entitlement');
select ok(not has_function_privilege('authenticated','public.grant_entitlement_from_verified_payment(uuid,text,text,text,integer,text,text)','EXECUTE'), 'authenticated cannot grant payment entitlement');
select ok(has_function_privilege('service_role','public.grant_entitlement_from_verified_payment(uuid,text,text,text,integer,text,text)','EXECUTE'), 'service role can call verified-payment RPC');
select ok(not has_function_privilege('authenticated','public.redeem_access_code_hash(uuid,text)','EXECUTE'), 'browser user cannot call code redemption RPC directly');
select ok((select relrowsecurity from pg_class where oid='public.product_assets'::regclass), 'product_assets has RLS');
select is((select count(*)::integer from pg_policies where schemaname='public' and tablename='product_assets'), 0, 'product_assets has no browser-facing RLS policies');
select is((select count(*)::integer from pg_policies where schemaname='storage' and tablename='objects' and (coalesce(qual,'') ilike '%course-files%' or coalesce(with_check,'') ilike '%course-files%')), 0, 'course-files has no direct storage-object policies');
select ok((select public = false from storage.buckets where id='course-files'), 'course-files bucket is private');
-- As Student A, only A's entitlement is visible; Student B's entitlement is not.
set local role authenticated;
select set_config('request.jwt.claim.sub','10000000-0000-4000-8000-000000000001',true);
select is((select count(*)::integer from public.entitlements where product_id='20000000-0000-4000-8000-000000000001'), 1, 'student A sees own entitlement');
select is((select count(*)::integer from public.entitlements where user_id='10000000-0000-4000-8000-000000000002'), 0, 'student A cannot see student B entitlement');

select is((select count(*)::integer from public.profiles), 1, 'student A sees only own profile');
select is((select count(*)::integer from public.profiles where user_id='10000000-0000-4000-8000-000000000002'), 0, 'student A cannot see student B profile');
select is((select count(*)::integer from public.orders), 1, 'student A sees only own order');
select is((select count(*)::integer from public.orders where user_id='10000000-0000-4000-8000-000000000002'), 0, 'student A cannot see student B order');
select is((select count(*)::integer from public.payments), 1, 'student A sees only own payment');
select is((select count(*)::integer from public.payments where order_id='50000000-0000-4000-8000-000000000002'), 0, 'student A cannot see student B payment');

select is((select count(*)::integer from public.product_assets), 0, 'student A cannot read private asset catalogue directly');
select is((select count(*)::integer from storage.objects where bucket_id='course-files'), 0, 'student A cannot list or read private course storage objects');
select is((select count(*)::integer from public.entitlements
  where user_id='10000000-0000-4000-8000-000000000001'
    and product_id='20000000-0000-4000-8000-000000000002'
    and status='active' and starts_at <= now()
    and (ends_at is null or ends_at > now())), 0, 'expired entitlement is not eligible for download');
select is((select count(*)::integer from public.entitlements
  where user_id='10000000-0000-4000-8000-000000000001'
    and product_id='20000000-0000-4000-8000-000000000003'
    and status='active' and starts_at <= now()
    and (ends_at is null or ends_at > now())), 0, 'revoked entitlement is not eligible for download');
select is((select count(*)::integer from public.entitlements
  where user_id='10000000-0000-4000-8000-000000000001'
    and product_id='20000000-0000-4000-8000-000000000004'
    and status='active' and starts_at <= now()
    and (ends_at is null or ends_at > now())), 0, 'future entitlement is not eligible for download');

reset role;

-- Anonymous visitors must not be able to inspect private assets or objects.
set local role anon;
select set_config('request.jwt.claim.role','anon',true);
select is((select count(*)::integer from public.product_assets), 0, 'anonymous visitor cannot read private asset catalogue');
select is((select count(*)::integer from storage.objects where bucket_id='course-files'), 0, 'anonymous visitor cannot list or read private course storage objects');
reset role;

-- Sensitive operational tables must have no browser-facing policies.
select is((select count(*)::integer from pg_policies where schemaname='public' and tablename in
  ('user_roles','payment_events','access_code_batches','access_codes','code_redemption_attempts','audit_logs')), 0,
  'sensitive operational tables have no browser-facing RLS policies');

-- Public catalogue exposes only active products and current active prices.
set local role anon;
select set_config('request.jwt.claim.role','anon',true);
select is((select count(*)::integer from public.products where id='20000000-0000-4000-8000-000000000001'), 1,
  'anonymous visitor can see an active product');
select is((select count(*)::integer from public.products where id='20000000-0000-4000-8000-000000000005'), 0,
  'anonymous visitor cannot see an inactive product');
select is((select count(*)::integer from public.product_prices where id='40000000-0000-4000-8000-000000000001'), 1,
  'anonymous visitor can see an active price for an active product');
select is((select count(*)::integer from public.product_prices where id='40000000-0000-4000-8000-000000000002'), 0,
  'anonymous visitor cannot see an inactive price');
reset role;

-- Seed a one-time code and a separate rate-limit fixture for service-role RPC tests.
insert into public.access_code_batches (id,name,product_id,quantity,expires_at,created_by)
values
 ('70000000-0000-4000-8000-000000000001','RPC redemption test','20000000-0000-4000-8000-000000000001',1,null,'10000000-0000-4000-8000-000000000001')
on conflict (id) do nothing;

insert into public.access_codes (id,batch_id,product_id,code_hash,expires_at)
values
 ('71000000-0000-4000-8000-000000000001','70000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001',repeat('a',64),null)
on conflict (id) do nothing;

insert into public.code_redemption_attempts (user_id,succeeded,attempted_at)
select '10000000-0000-4000-8000-000000000002',false,now()
from generate_series(1,10);

insert into public.orders (id,user_id,product_id,price_id,status,amount_paise,currency,gateway,idempotency_key)
values
 ('50000000-0000-4000-8000-000000000003','10000000-0000-4000-8000-000000000001','20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','pending',49900,'INR','razorpay','payment-rpc-order-a'),
 ('50000000-0000-4000-8000-000000000004','10000000-0000-4000-8000-000000000002','20000000-0000-4000-8000-000000000001','40000000-0000-4000-8000-000000000001','pending',49900,'INR','razorpay','payment-rpc-order-b')
on conflict (id) do nothing;

-- Trusted server role is required for administrative issuance and redemption RPCs.
set local role service_role;
select set_config('request.jwt.claim.role','service_role',true);

-- Atomic admin batch RPC stores only hashes and records the issuance.
select public.create_access_code_batch(
  '10000000-0000-4000-8000-000000000001','RPC batch test','20000000-0000-4000-8000-000000000001',
  null,array[repeat('e',64),repeat('f',64)]);
select is((select quantity from public.access_code_batches where name='RPC batch test'),2,
  'batch RPC creates the requested number of codes');
select is((select count(*)::integer from public.access_codes
  where batch_id=(select id from public.access_code_batches where name='RPC batch test')
    and code_hash in (repeat('e',64),repeat('f',64))),2,
  'batch RPC stores both supplied hashes');
select is((select count(*)::integer from public.audit_logs
  where action='access_code_batch_created' and target_type='access_code_batch'
    and target_id=(select id::text from public.access_code_batches where name='RPC batch test')),1,
  'batch creation is audited');

-- Exercise redemption and payment RPCs under the same trusted server role.
select is(public.redeem_access_code_hash('10000000-0000-4000-8000-000000000001',repeat('a',64))->>'ok','true',
  'valid code is redeemed successfully');
select is((select status from public.access_codes where id='71000000-0000-4000-8000-000000000001'),'redeemed',
  'successful redemption consumes the code');
select is((select count(*)::integer from public.entitlements
  where user_id='10000000-0000-4000-8000-000000000001' and product_id='20000000-0000-4000-8000-000000000001'),1,
  'successful redemption preserves the single code entitlement without duplication');
select is((select count(*)::integer from public.code_redemption_attempts
  where user_id='10000000-0000-4000-8000-000000000001' and succeeded),1,
  'successful redemption records a successful attempt');
select is(public.redeem_access_code_hash('10000000-0000-4000-8000-000000000001',repeat('a',64))->>'ok','false',
  'a redeemed code cannot be reused');
select is((select count(*)::integer from public.code_redemption_attempts
  where user_id='10000000-0000-4000-8000-000000000001' and not succeeded),1,
  'reuse attempt is recorded as failed');
select is(public.redeem_access_code_hash('10000000-0000-4000-8000-000000000002',repeat('b',64))->>'ok','false',
  'redemption is denied after ten recent attempts');
select is((select count(*)::integer from public.code_redemption_attempts
  where user_id='10000000-0000-4000-8000-000000000002'),11,
  'rate-limited redemption is also recorded');

-- Verified payment event grants access once and records an auditable capture.
select is(public.grant_entitlement_from_verified_payment(
  '50000000-0000-4000-8000-000000000003','razorpay','pay-rpc-a','evt-rpc-shared',49900,'INR',repeat('c',64)),true,
  'first verified payment event is accepted');
select is((select status from public.orders where id='50000000-0000-4000-8000-000000000003'),'paid',
  'verified payment marks its order paid');
select is((select count(*)::integer from public.payments where order_id='50000000-0000-4000-8000-000000000003' and status='captured'),1,
  'verified payment creates one captured payment record');
select is((select count(*)::integer from public.entitlements where order_id='50000000-0000-4000-8000-000000000003'),1,
  'verified payment grants one order-linked entitlement');
select is((select count(*)::integer from public.payment_events where gateway='razorpay' and gateway_event_id='evt-rpc-shared' and signature_verified),1,
  'verified event is recorded once as signature-verified');
select is((select count(*)::integer from public.audit_logs where action='payment_captured' and target_id='50000000-0000-4000-8000-000000000003'),1,
  'verified payment writes an audit record');
select is(public.grant_entitlement_from_verified_payment(
  '50000000-0000-4000-8000-000000000004','razorpay','pay-rpc-b','evt-rpc-shared',49900,'INR',repeat('d',64)),false,
  'duplicate provider event is ignored for a second order');
select is((select status from public.orders where id='50000000-0000-4000-8000-000000000004'),'pending',
  'duplicate event does not mark the second order paid');
select is(public.grant_entitlement_from_verified_payment(
  '50000000-0000-4000-8000-000000000003','razorpay','pay-rpc-a','evt-rpc-shared',49900,'INR',repeat('c',64)),false,
  'already-paid order cannot grant entitlement twice');

reset role;

select * from finish();
rollback;
