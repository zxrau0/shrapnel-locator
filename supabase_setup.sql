-- الصقي هذا كامل في Supabase: SQL Editor ثم اضغطي Run
-- يسوي جدول يحفظ كل سقوط

create table if not exists public.impacts (
  id bigint primary key,
  created_at timestamptz not null default now(),
  data jsonb not null
);

alter table public.impacts enable row level security;

grant select, insert on public.impacts to anon;

create policy "anyone can read impacts"
  on public.impacts for select to anon using (true);

create policy "bridge can add impacts"
  on public.impacts for insert to anon with check (true);
