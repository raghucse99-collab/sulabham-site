-- Private course-file catalogue and entitlement-gated delivery.
-- Files are stored only in the private "course-files" bucket.
begin;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('course-files', 'course-files', false, 52428800, array['application/pdf'])
on conflict (id) do update
set name = excluded.name,
    public = false,
    file_size_limit = excluded.file_size_limit,
    allowed_mime_types = excluded.allowed_mime_types;

create table if not exists public.product_assets (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.products(id) on delete restrict,
  title text not null check (char_length(title) between 2 and 160),
  description text not null default '',
  asset_type text not null default 'pdf' check (asset_type = 'pdf'),
  object_path text not null unique check (
    object_path !~ '^/' and
    object_path !~ '(^|/)\.\.(/|$)' and
    object_path !~ '[?%#]'
  ),
  file_name text not null check (char_length(file_name) between 1 and 180),
  sort_order integer not null default 0 check (sort_order between 0 and 10000),
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists product_assets_product_active_sort_idx
  on public.product_assets(product_id, active, sort_order);

alter table public.product_assets enable row level security;
-- Intentionally no anon/authenticated policies. Reads and writes are server-only.
-- Never store public URLs here; object_path is a private bucket-relative path.

drop trigger if exists product_assets_set_updated_at on public.product_assets;
create trigger product_assets_set_updated_at before update on public.product_assets
for each row execute function public.set_updated_at();

commit;
