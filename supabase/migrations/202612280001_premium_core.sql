-- Sulabham Premium staging schema
-- Apply only to a dedicated Supabase STAGING project after local review.
-- No secrets, payment credentials, customer records or live codes belong in this migration.
begin;

create extension if not exists pgcrypto;

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text check (display_name is null or char_length(display_name) between 1 and 100),
  preferred_language text not null default 'en' check (preferred_language in ('en','te')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.user_roles (
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('admin','support','content_manager')),
  granted_by uuid references auth.users(id) on delete set null,
  granted_at timestamptz not null default now(),
  primary key (user_id, role)
);

create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  sku text not null unique check (sku ~ '^[A-Z0-9][A-Z0-9_-]{1,63}$'),
  slug text not null unique check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  title text not null check (char_length(title) between 2 and 160),
  description text not null default '',
  product_type text not null check (product_type in ('pdf','course','test_series','bundle','subscription')),
  exam_category text not null default 'AP',
  access_duration_days integer check (access_duration_days is null or access_duration_days between 1 and 3650),
  active boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.product_prices (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products(id) on delete restrict,
  amount_paise integer not null check (amount_paise > 0),
  currency char(3) not null default 'INR' check (currency = 'INR'),
  active boolean not null default true,
  valid_from timestamptz not null default now(),
  valid_until timestamptz,
  created_at timestamptz not null default now(),
  check (valid_until is null or valid_until > valid_from)
);
create unique index if not exists one_current_price_per_product
  on public.product_prices(product_id) where active and valid_until is null;

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete restrict,
  product_id uuid not null references public.products(id) on delete restrict,
  price_id uuid not null references public.product_prices(id) on delete restrict,
  status text not null default 'pending' check (status in ('pending','paid','failed','cancelled','partially_refunded','refunded')),
  amount_paise integer not null check (amount_paise > 0),
  currency char(3) not null default 'INR' check (currency = 'INR'),
  gateway text check (gateway is null or gateway in ('razorpay','cashfree','manual')),
  gateway_order_id text,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  paid_at timestamptz,
  updated_at timestamptz not null default now(),
  unique (user_id, idempotency_key),
  unique (gateway, gateway_order_id)
);

create table if not exists public.payments (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete restrict,
  gateway text not null check (gateway in ('razorpay','cashfree','manual')),
  gateway_payment_id text not null,
  amount_paise integer not null check (amount_paise > 0),
  currency char(3) not null default 'INR' check (currency = 'INR'),
  status text not null check (status in ('authorized','captured','failed','refunded','partially_refunded')),
  captured_at timestamptz,
  created_at timestamptz not null default now(),
  unique (gateway, gateway_payment_id)
);

create table if not exists public.payment_events (
  id uuid primary key default gen_random_uuid(),
  gateway text not null check (gateway in ('razorpay','cashfree')),
  gateway_event_id text not null,
  order_id uuid references public.orders(id) on delete restrict,
  payload_sha256 text not null check (payload_sha256 ~ '^[a-f0-9]{64}$'),
  signature_verified boolean not null default false,
  processed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (gateway, gateway_event_id)
);

create table if not exists public.entitlements (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete restrict,
  product_id uuid not null references public.products(id) on delete restrict,
  order_id uuid references public.orders(id) on delete restrict,
  status text not null default 'active' check (status in ('active','revoked','expired')),
  starts_at timestamptz not null default now(),
  ends_at timestamptz,
  created_at timestamptz not null default now(),
  revoked_at timestamptz,
  unique (user_id, product_id, order_id),
  check (ends_at is null or ends_at > starts_at)
);
create index if not exists entitlements_user_status_idx on public.entitlements(user_id,status);

create table if not exists public.access_code_batches (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(name) between 2 and 120),
  product_id uuid not null references public.products(id) on delete restrict,
  quantity integer not null check (quantity between 1 and 5000),
  expires_at timestamptz,
  created_by uuid not null references auth.users(id) on delete restrict,
  created_at timestamptz not null default now(),
  revoked_at timestamptz
);

create table if not exists public.access_codes (
  id uuid primary key default gen_random_uuid(),
  batch_id uuid not null references public.access_code_batches(id) on delete restrict,
  product_id uuid not null references public.products(id) on delete restrict,
  code_hash text not null unique check (code_hash ~ '^[a-f0-9]{64}$'),
  status text not null default 'active' check (status in ('active','redeemed','revoked','expired')),
  redeemed_by uuid references auth.users(id) on delete restrict,
  redeemed_at timestamptz,
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  check ((status = 'redeemed') = (redeemed_by is not null and redeemed_at is not null))
);
create index if not exists access_codes_batch_idx on public.access_codes(batch_id,status);

create table if not exists public.code_redemption_attempts (
  id bigint generated always as identity primary key,
  user_id uuid references auth.users(id) on delete set null,
  attempted_at timestamptz not null default now(),
  succeeded boolean not null default false
);
create index if not exists code_attempts_user_time_idx on public.code_redemption_attempts(user_id,attempted_at desc);

create table if not exists public.audit_logs (
  id bigint generated always as identity primary key,
  actor_user_id uuid references auth.users(id) on delete set null,
  action text not null check (char_length(action) between 2 and 100),
  target_type text not null check (char_length(target_type) between 2 and 80),
  target_id text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);
create index if not exists audit_logs_created_idx on public.audit_logs(created_at desc);

-- Create a profile when Supabase Auth creates a student.
create or replace function public.handle_new_user()
returns trigger language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.profiles(user_id, display_name)
  values (new.id, nullif(new.raw_user_meta_data ->> 'display_name',''))
  on conflict (user_id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created_profile on auth.users;
create trigger on_auth_user_created_profile
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Updated timestamp trigger.
create or replace function public.set_updated_at()
returns trigger language plpgsql set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
drop trigger if exists profiles_set_updated_at on public.profiles;
create trigger profiles_set_updated_at before update on public.profiles
for each row execute function public.set_updated_at();
drop trigger if exists products_set_updated_at on public.products;
create trigger products_set_updated_at before update on public.products
for each row execute function public.set_updated_at();
drop trigger if exists orders_set_updated_at on public.orders;
create trigger orders_set_updated_at before update on public.orders
for each row execute function public.set_updated_at();

-- Public-facing product catalogue only. Prices are visible only when active.
alter table public.profiles enable row level security;
alter table public.user_roles enable row level security;
alter table public.products enable row level security;
alter table public.product_prices enable row level security;
alter table public.orders enable row level security;
alter table public.payments enable row level security;
alter table public.payment_events enable row level security;
alter table public.entitlements enable row level security;
alter table public.access_code_batches enable row level security;
alter table public.access_codes enable row level security;
alter table public.code_redemption_attempts enable row level security;
alter table public.audit_logs enable row level security;

drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own" on public.profiles for select to authenticated
using (user_id = (select auth.uid()));
drop policy if exists "profiles_update_own" on public.profiles;
create policy "profiles_update_own" on public.profiles for update to authenticated
using (user_id = (select auth.uid()))
with check (user_id = (select auth.uid()));

drop policy if exists "products_read_active" on public.products;
create policy "products_read_active" on public.products for select to anon, authenticated
using (active = true);
drop policy if exists "prices_read_active_for_active_products" on public.product_prices;
create policy "prices_read_active_for_active_products" on public.product_prices for select to anon, authenticated
using (active = true and (valid_until is null or valid_until > now())
  and exists (select 1 from public.products p where p.id = product_id and p.active = true));

drop policy if exists "orders_read_own" on public.orders;
create policy "orders_read_own" on public.orders for select to authenticated
using (user_id = (select auth.uid()));
drop policy if exists "payments_read_own" on public.payments;
create policy "payments_read_own" on public.payments for select to authenticated
using (exists (select 1 from public.orders o where o.id = order_id and o.user_id = (select auth.uid())));
drop policy if exists "entitlements_read_own" on public.entitlements;
create policy "entitlements_read_own" on public.entitlements for select to authenticated
using (user_id = (select auth.uid()));

-- Deliberately no client policies for roles, payment events, codes, attempts or audit logs.
-- Edge Functions use server-side authorization and the Supabase secret key for privileged writes.

-- A payment can grant access only after a trusted provider adapter verifies the webhook signature.
-- This RPC is executable only by the server service role. Do not call from browser code.
create or replace function public.grant_entitlement_from_verified_payment(
  p_order_id uuid,
  p_gateway text,
  p_gateway_payment_id text,
  p_gateway_event_id text,
  p_amount_paise integer,
  p_currency text,
  p_payload_sha256 text
) returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_order public.orders%rowtype;
begin
  if coalesce(auth.role(),'') <> 'service_role' then
    raise exception 'not_authorized';
  end if;
  if p_gateway not in ('razorpay','cashfree')
     or p_amount_paise <= 0
     or p_currency <> 'INR'
     or p_payload_sha256 !~ '^[a-f0-9]{64}$'
     or length(p_gateway_event_id) < 3
     or length(p_gateway_payment_id) < 3 then
    raise exception 'invalid_payment_event';
  end if;

  select * into v_order from public.orders where id = p_order_id for update;
  if not found then raise exception 'order_not_found'; end if;
  if v_order.status = 'paid' then
    return false;
  end if;
  if v_order.status <> 'pending'
     or v_order.amount_paise <> p_amount_paise
     or v_order.currency <> p_currency
     or v_order.gateway is distinct from p_gateway then
    raise exception 'order_payment_mismatch';
  end if;

  insert into public.payment_events(gateway,gateway_event_id,order_id,payload_sha256,signature_verified,processed_at)
  values (p_gateway,p_gateway_event_id,p_order_id,p_payload_sha256,true,now())
  on conflict (gateway,gateway_event_id) do nothing;
  if not found then return false; end if;

  insert into public.payments(order_id,gateway,gateway_payment_id,amount_paise,currency,status,captured_at)
  values (p_order_id,p_gateway,p_gateway_payment_id,p_amount_paise,p_currency,'captured',now());

  update public.orders set status='paid',paid_at=now(),updated_at=now()
  where id=p_order_id;

  insert into public.entitlements(user_id,product_id,order_id,ends_at)
  select o.user_id,o.product_id,o.id,
    case when p.access_duration_days is null then null
      else now() + make_interval(days => p.access_duration_days) end
  from public.orders o join public.products p on p.id=o.product_id
  where o.id=p_order_id
  on conflict (user_id,product_id,order_id) do nothing;

  insert into public.audit_logs(actor_user_id,action,target_type,target_id,details)
  values (v_order.user_id,'payment_captured','order',p_order_id::text,
    jsonb_build_object('gateway',p_gateway,'payment_id',p_gateway_payment_id,'amount_paise',p_amount_paise));
  return true;
end;
$$;

revoke all on function public.grant_entitlement_from_verified_payment(uuid,text,text,text,integer,text,text) from public, anon, authenticated;
grant execute on function public.grant_entitlement_from_verified_payment(uuid,text,text,text,integer,text,text) to service_role;

commit;
