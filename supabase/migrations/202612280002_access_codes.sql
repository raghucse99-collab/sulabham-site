-- Atomic access-code issuance and redemption RPCs.
-- Call only from authenticated Edge Functions using the server secret key.
begin;

create or replace function public.create_access_code_batch(
  p_actor uuid,
  p_name text,
  p_product_id uuid,
  p_expires_at timestamptz,
  p_code_hashes text[]
) returns uuid
language plpgsql security definer set search_path = ''
as $$
declare
  v_batch_id uuid;
  v_product_active boolean;
  v_hash text;
begin
  if coalesce(auth.role(),'') <> 'service_role' then raise exception 'not_authorized'; end if;
  if p_actor is null or p_name is null or char_length(p_name) not between 2 and 120
     or p_code_hashes is null or cardinality(p_code_hashes) not between 1 and 500 then
    raise exception 'invalid_batch';
  end if;
  if exists (select 1 from unnest(p_code_hashes) as u(code_hash) where u.code_hash !~ '^[a-f0-9]{64})
     or (select count(distinct u.code_hash) from unnest(p_code_hashes) as u(code_hash)) <> cardinality(p_code_hashes) then
    raise exception 'invalid_code_hashes';
  end if;
  select active into v_product_active from public.products where id=p_product_id;
  if coalesce(v_product_active,false) is not true then raise exception 'product_not_active'; end if;

  insert into public.access_code_batches(name,product_id,quantity,expires_at,created_by)
  values (p_name,p_product_id,cardinality(p_code_hashes),p_expires_at,p_actor)
  returning id into v_batch_id;

  foreach v_hash in array p_code_hashes loop
    insert into public.access_codes(batch_id,product_id,code_hash,expires_at)
    values (v_batch_id,p_product_id,v_hash,p_expires_at);
  end loop;

  insert into public.audit_logs(actor_user_id,action,target_type,target_id,details)
  values (p_actor,'access_code_batch_created','access_code_batch',v_batch_id::text,
    jsonb_build_object('product_id',p_product_id,'quantity',cardinality(p_code_hashes),'expires_at',p_expires_at));
  return v_batch_id;
end;
$$;

create or replace function public.redeem_access_code_hash(
  p_user_id uuid,
  p_code_hash text
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_code public.access_codes%rowtype;
  v_batch public.access_code_batches%rowtype;
  v_active boolean;
  v_attempts integer;
begin
  if coalesce(auth.role(),'') <> 'service_role' then raise exception 'not_authorized'; end if;
  if p_user_id is null or p_code_hash !~ '^[a-f0-9]{64}$' then raise exception 'invalid_request'; end if;

  perform pg_advisory_xact_lock(hashtextextended(p_user_id::text, 0));
  select count(*) into v_attempts from public.code_redemption_attempts
  where user_id=p_user_id and attempted_at > now() - interval '15 minutes';
  if v_attempts >= 10 then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  select * into v_code from public.access_codes where code_hash=p_code_hash for update;
  if not found or v_code.status <> 'active' then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  select * into v_batch from public.access_code_batches where id=v_code.batch_id;
  select active into v_active from public.products where id=v_code.product_id;
  if v_batch.revoked_at is not null
     or (v_batch.expires_at is not null and v_batch.expires_at <= now())
     or (v_code.expires_at is not null and v_code.expires_at <= now())
     or coalesce(v_active,false) is not true then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  update public.access_codes set status='redeemed',redeemed_by=p_user_id,redeemed_at=now()
  where id=v_code.id and status='active';
  if not found then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  insert into public.entitlements(user_id,product_id,order_id,ends_at)
  values(p_user_id,v_code.product_id,null,
    case when (select access_duration_days from public.products where id=v_code.product_id) is null then null
    else now() + make_interval(days => (select access_duration_days from public.products where id=v_code.product_id)) end)
  on conflict do nothing;

  insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,true);
  insert into public.audit_logs(actor_user_id,action,target_type,target_id,details)
  values(p_user_id,'access_code_redeemed','access_code',v_code.id::text,
    jsonb_build_object('product_id',v_code.product_id,'batch_id',v_code.batch_id));
  return jsonb_build_object('ok',true,'product_id',v_code.product_id);
end;
$$;

revoke all on function public.create_access_code_batch(uuid,text,uuid,timestamptz,text[]) from public,anon,authenticated;
revoke all on function public.redeem_access_code_hash(uuid,text) from public,anon,authenticated;
grant execute on function public.create_access_code_batch(uuid,text,uuid,timestamptz,text[]) to service_role;
grant execute on function public.redeem_access_code_hash(uuid,text) to service_role;
commit;
)
     or (select count(distinct u.code_hash) from unnest(p_code_hashes) as u(code_hash)) <> cardinality(p_code_hashes) then
    raise exception 'invalid_code_hashes';
  end if;
  select active into v_product_active from public.products where id=p_product_id;
  if coalesce(v_product_active,false) is not true then raise exception 'product_not_active'; end if;

  insert into public.access_code_batches(name,product_id,quantity,expires_at,created_by)
  values (p_name,p_product_id,cardinality(p_code_hashes),p_expires_at,p_actor)
  returning id into v_batch_id;

  foreach v_hash in array p_code_hashes loop
    insert into public.access_codes(batch_id,product_id,code_hash,expires_at)
    values (v_batch_id,p_product_id,v_hash,p_expires_at);
  end loop;

  insert into public.audit_logs(actor_user_id,action,target_type,target_id,details)
  values (p_actor,'access_code_batch_created','access_code_batch',v_batch_id::text,
    jsonb_build_object('product_id',p_product_id,'quantity',cardinality(p_code_hashes),'expires_at',p_expires_at));
  return v_batch_id;
end;
$$;

create or replace function public.redeem_access_code_hash(
  p_user_id uuid,
  p_code_hash text
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  v_code public.access_codes%rowtype;
  v_batch public.access_code_batches%rowtype;
  v_active boolean;
  v_attempts integer;
begin
  if coalesce(auth.role(),'') <> 'service_role' then raise exception 'not_authorized'; end if;
  if p_user_id is null or p_code_hash !~ '^[a-f0-9]{64}$' then raise exception 'invalid_request'; end if;

  select count(*) into v_attempts from public.code_redemption_attempts
  where user_id=p_user_id and attempted_at > now() - interval '15 minutes';
  if v_attempts >= 10 then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  select * into v_code from public.access_codes where code_hash=p_code_hash for update;
  if not found or v_code.status <> 'active' then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  select * into v_batch from public.access_code_batches where id=v_code.batch_id;
  select active into v_active from public.products where id=v_code.product_id;
  if v_batch.revoked_at is not null
     or (v_batch.expires_at is not null and v_batch.expires_at <= now())
     or (v_code.expires_at is not null and v_code.expires_at <= now())
     or coalesce(v_active,false) is not true then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  update public.access_codes set status='redeemed',redeemed_by=p_user_id,redeemed_at=now()
  where id=v_code.id and status='active';
  if not found then
    insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,false);
    return jsonb_build_object('ok',false);
  end if;

  insert into public.entitlements(user_id,product_id,order_id,ends_at)
  values(p_user_id,v_code.product_id,null,
    case when (select access_duration_days from public.products where id=v_code.product_id) is null then null
    else now() + make_interval(days => (select access_duration_days from public.products where id=v_code.product_id)) end)
  on conflict do nothing;

  insert into public.code_redemption_attempts(user_id,succeeded) values(p_user_id,true);
  insert into public.audit_logs(actor_user_id,action,target_type,target_id,details)
  values(p_user_id,'access_code_redeemed','access_code',v_code.id::text,
    jsonb_build_object('product_id',v_code.product_id,'batch_id',v_code.batch_id));
  return jsonb_build_object('ok',true,'product_id',v_code.product_id);
end;
$$;

revoke all on function public.create_access_code_batch(uuid,text,uuid,timestamptz,text[]) from public,anon,authenticated;
revoke all on function public.redeem_access_code_hash(uuid,text) from public,anon,authenticated;
grant execute on function public.create_access_code_batch(uuid,text,uuid,timestamptz,text[]) to service_role;
grant execute on function public.redeem_access_code_hash(uuid,text) to service_role;
commit;
