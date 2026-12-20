-- ============================================================
-- 삼성라이온즈 웹앱 · Supabase 실시간 설정(2단계) 초기 설정 SQL
-- ------------------------------------------------------------
-- 사용 방법: Supabase 대시보드 → 왼쪽 SQL Editor → New query →
--           이 파일 내용을 그대로 붙여 넣고 오른쪽 아래 [Run] 한 번만 누르세요.
-- 여러 번 실행해도 안전합니다. (비밀번호·데이터·설정을 덮어쓰지 않습니다.)
-- ============================================================

-- 0) 비밀번호 해시(crypt / gen_salt)용 pgcrypto 확장
create extension if not exists pgcrypto with schema extensions;

-- 1) 사이트 데이터(JSON 한 덩어리) -----------------------------------------
create table if not exists public.app_state (
  id text primary key,
  state jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

alter table public.app_state enable row level security;

-- 누구나(anon, authenticated) 'main' 한 행만 읽을 수 있다.
drop policy if exists "app_state_read_main" on public.app_state;
create policy "app_state_read_main"
  on public.app_state
  for select
  to anon, authenticated
  using (id = 'main');

-- 쓰기(INSERT/UPDATE/DELETE) 정책은 만들지 않는다.
-- 저장은 비밀번호 검사를 거치는 아래 SECURITY DEFINER 함수로만 가능하다.
revoke all on table public.app_state from anon, authenticated;
grant select on table public.app_state to anon, authenticated;

-- 2) 관리자 비밀번호 해시 — 클라이언트에서 전혀 접근할 수 없게 RLS + 정책 없음 --
create table if not exists public.app_admin (
  id text primary key,
  password_hash text not null,
  updated_at timestamptz not null default now()
);

alter table public.app_admin enable row level security;
revoke all on table public.app_admin from anon, authenticated;

-- 3) 초기 행 시드 ('{}' = 아직 웹앱에서 저장한 편집 내용 없음 → 정적 site-data.js 사용)
insert into public.app_state (id, state, updated_at)
values ('main', '{}'::jsonb, now())
on conflict (id) do nothing;

-- 4) 관리자(비밀번호) 함수들 -------------------------------------------------
--    모두 SECURITY DEFINER + search_path 고정(public, extensions)으로 동작한다.

-- 4-1) 비밀번호가 설정되어 있는지 확인
create or replace function public.get_admin_status()
returns jsonb
language sql
security definer
set search_path = public, extensions
as $$
  select jsonb_build_object(
    'has_password',
    exists (select 1 from public.app_admin where id = 'main')
  );
$$;

-- 4-2) 최초 1회 관리자 비밀번호 설정 (이미 설정되어 있으면 거부)
create or replace function public.setup_admin_password(p_password text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
begin
  if p_password is null or char_length(p_password) < 4 then
    raise exception 'PASSWORD_TOO_SHORT';
  end if;

  if exists (select 1 from public.app_admin where id = 'main') then
    raise exception 'ADMIN_ALREADY_SET';
  end if;

  begin
    insert into public.app_admin (id, password_hash, updated_at)
    values ('main', crypt(p_password, gen_salt('bf')), now());
  exception
    when unique_violation then
      raise exception 'ADMIN_ALREADY_SET';
  end;

  return jsonb_build_object('ok', true);
end;
$$;

-- 4-3) 비밀번호 확인 → true / false
create or replace function public.verify_admin_password(p_password text)
returns boolean
language sql
security definer
set search_path = public, extensions
as $$
  select exists (
    select 1
    from public.app_admin
    where id = 'main'
      and p_password is not null
      and password_hash = crypt(p_password, password_hash)
  );
$$;

-- 4-4) 편집한 사이트 상태 전체 저장 (비밀번호가 맞아야만 저장)
create or replace function public.save_app_state(p_password text, p_state jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_hash text;
  v_updated timestamptz;
begin
  select password_hash into v_hash from public.app_admin where id = 'main';

  if v_hash is null or p_password is null or v_hash <> crypt(p_password, v_hash) then
    raise exception 'INVALID_PASSWORD';
  end if;

  insert into public.app_state (id, state, updated_at)
  values ('main', coalesce(p_state, '{}'::jsonb), now())
  on conflict (id) do update
    set state = excluded.state,
        updated_at = now()
  returning updated_at into v_updated;

  return jsonb_build_object('ok', true, 'updated_at', v_updated);
end;
$$;

-- 4-5) 관리자 비밀번호 변경 (기존 비밀번호가 맞아야 함)
create or replace function public.change_admin_password(p_old text, p_new text)
returns jsonb
language plpgsql
security definer
set search_path = public, extensions
as $$
declare
  v_hash text;
begin
  select password_hash into v_hash from public.app_admin where id = 'main';

  if v_hash is null or p_old is null or v_hash <> crypt(p_old, v_hash) then
    raise exception 'INVALID_PASSWORD';
  end if;

  if p_new is null or char_length(p_new) < 4 then
    raise exception 'PASSWORD_TOO_SHORT';
  end if;

  update public.app_admin
     set password_hash = crypt(p_new, gen_salt('bf')),
         updated_at = now()
   where id = 'main';

  return jsonb_build_object('ok', true);
end;
$$;

-- 5) 실행 권한: 기본 PUBLIC 권한을 회수하고 anon, authenticated 에만 허용
revoke all on function public.get_admin_status() from public;
revoke all on function public.setup_admin_password(text) from public;
revoke all on function public.verify_admin_password(text) from public;
revoke all on function public.save_app_state(text, jsonb) from public;
revoke all on function public.change_admin_password(text, text) from public;

grant execute on function public.get_admin_status() to anon, authenticated;
grant execute on function public.setup_admin_password(text) to anon, authenticated;
grant execute on function public.verify_admin_password(text) to anon, authenticated;
grant execute on function public.save_app_state(text, jsonb) to anon, authenticated;
grant execute on function public.change_admin_password(text, text) to anon, authenticated;

-- 6) PostgREST 스키마 캐시에 새 테이블·함수를 바로 반영
notify pgrst, 'reload schema';
