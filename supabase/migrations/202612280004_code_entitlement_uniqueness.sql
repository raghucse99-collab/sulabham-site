-- Prevent duplicate code-only entitlements for the same student/product.
-- Paid-order entitlements remain individually traceable to their order.
begin;
create unique index if not exists one_code_entitlement_per_user_product
  on public.entitlements(user_id, product_id)
  where order_id is null;
commit;
