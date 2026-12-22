-- Accountant partners (services/runtime/app/billing/partners.py). Schema `accnomos`, same rules as 0001_accounts.sql.
--
-- An accountant is added by an admin and given codes for their clients: one standing discount (percent, on every
-- payment) and any number of free-month codes. A client who uses one is linked to that accountant (`referrals`, one
-- live link per account), and each plan payment they make while linked adds a line to `commissions`: a share of what
-- was paid, ex VAT. Lines are never changed: a refund is a negative line, and a payout marks the lines it settled.
-- Nothing here moves money: an admin pays the accountant and records it.
--
-- It also adds `accounts.unpaid_since`: when paying stopped (a missed payment, or a trial or plan that ended). The app is
-- read-only for 30 days from then and locked after that (services/runtime/app/billing/service.py). Accounts that are
-- already unpaid when this runs get their 30 days from now.
--
-- Row-level security is ON and there are NO policies: only the runtime, with the service-role key, reads and writes.
--
-- Run once in the Supabase SQL editor (or `supabase db push`), after 0001 and before the runtime that uses it.
-- Re-running is safe: every statement is idempotent.

alter table accnomos.accounts add column if not exists unpaid_since timestamptz;
update accnomos.accounts set unpaid_since = now()
where unpaid_since is null and status in ('past_due', 'trial_ended', 'cancelled');

create table if not exists accnomos.accountants (
  id                 uuid primary key default gen_random_uuid(),
  name               text not null check (char_length(name) between 1 and 120),
  firm               text check (char_length(firm) <= 120),
  email              text not null check (email = lower(email)),   -- what they sign in with
  commission_percent integer not null default 25 check (commission_percent between 0 and 100),
  code               text,                                         -- their current discount code (promo_codes)
  active             boolean not null default true,
  auth_kind          text check (auth_kind in ('microsoft', 'google')),  -- set the first time they sign in
  auth_subject       text,
  notes              text,                                         -- admin only
  created_by         text,
  created_at         timestamptz not null default now()
);
create unique index if not exists accountants_email_idx on accnomos.accountants (email);
create unique index if not exists accountants_auth_idx on accnomos.accountants (auth_kind, auth_subject);

alter table accnomos.promo_codes add column if not exists accountant_id uuid references accnomos.accountants (id);
alter table accnomos.promo_codes add column if not exists forever boolean not null default false; -- every payment
create index if not exists promo_codes_accountant_idx on accnomos.promo_codes (accountant_id);

create table if not exists accnomos.referrals (
  id            uuid primary key default gen_random_uuid(),
  account_id    uuid not null references accnomos.accounts (id) on delete cascade,
  accountant_id uuid not null references accnomos.accountants (id),
  code          text,
  started_at    timestamptz not null default now(),
  ended_at      timestamptz,
  ended_by      text check (ended_by in ('client', 'accountant', 'admin'))
);
create unique index if not exists referrals_live_idx on accnomos.referrals (account_id) where ended_at is null;
create index if not exists referrals_accountant_idx on accnomos.referrals (accountant_id, started_at desc);

create table if not exists accnomos.commission_payouts (
  id            uuid primary key default gen_random_uuid(),
  accountant_id uuid not null references accnomos.accountants (id),
  paid_at       timestamptz not null default now(),
  amount_pence  integer not null check (amount_pence > 0),
  reference     text check (char_length(reference) <= 200),
  admin_email   text not null
);
create index if not exists commission_payouts_accountant_idx
  on accnomos.commission_payouts (accountant_id, paid_at desc);

create table if not exists accnomos.commissions (
  id            uuid primary key default gen_random_uuid(),
  created_at    timestamptz not null default now(),
  accountant_id uuid not null references accnomos.accountants (id),
  account_id    uuid references accnomos.accounts (id) on delete set null,
  kind          text not null check (kind in ('payment', 'refund', 'adjustment')),
  source_ref    text not null unique,         -- the provider's payment or refund id: each counts once
  payment_ref   text,                         -- payment and refund lines: the payment they belong to
  gross_pence   integer not null default 0,   -- what the client paid, VAT included
  net_pence     integer not null default 0,   -- the same ex VAT: what the commission is worked out on
  percent       integer not null default 0,
  amount_pence  integer not null,             -- the commission; negative for a refund
  plan_code     text,
  note          text check (char_length(note) <= 300),
  payout_id     uuid references accnomos.commission_payouts (id)
);
create index if not exists commissions_accountant_idx on accnomos.commissions (accountant_id, created_at desc);
create index if not exists commissions_payment_idx on accnomos.commissions (payment_ref);
create index if not exists commissions_unpaid_idx on accnomos.commissions (accountant_id) where payout_id is null;

alter table accnomos.accountants enable row level security;
alter table accnomos.referrals enable row level security;
alter table accnomos.commission_payouts enable row level security;
alter table accnomos.commissions enable row level security;

-- Every accountant's numbers: linked clients by standing, and commission owed and paid.
create or replace function accnomos.accountant_stats()
returns jsonb language sql stable set search_path = accnomos, pg_temp as $$
  select coalesce(jsonb_agg(jsonb_build_object(
    'accountant_id', p.id,
    'linked', c.linked, 'paying', c.paying, 'trialing', c.trialing, 'free', c.free,
    'owed_pence', (select coalesce(sum(amount_pence), 0) from commissions x
                   where x.accountant_id = p.id and x.payout_id is null),
    'paid_pence', (select coalesce(sum(amount_pence), 0) from commission_payouts y where y.accountant_id = p.id)
  )), '[]')
  from accountants p
  cross join lateral (
    select count(*) as linked,
           count(*) filter (where a.status = 'active') as paying,
           count(*) filter (where a.status = 'trialing') as trialing,
           count(*) filter (where a.status = 'comped') as free
    from referrals r join accounts a on a.id = r.account_id
    where r.accountant_id = p.id and r.ended_at is null
  ) c;
$$;

-- Record that everything owed was paid. Refused (ok: false) when nothing is owed, or when what is owed is not
-- p_expected: a payment or refund came in after the admin looked.
create or replace function accnomos.pay_commissions(p_accountant uuid, p_expected integer, p_reference text,
                                                    p_admin text)
returns jsonb language plpgsql set search_path = accnomos, pg_temp as $$
declare
  lines uuid[];
  owed integer;
  p commission_payouts%rowtype;
begin
  perform 1 from accountants where id = p_accountant for update;
  select array_agg(id), coalesce(sum(amount_pence), 0) into lines, owed
  from commissions where accountant_id = p_accountant and payout_id is null;
  if owed <= 0 or owed <> p_expected then
    return jsonb_build_object('ok', false, 'owed_pence', owed);
  end if;
  insert into commission_payouts (accountant_id, amount_pence, reference, admin_email)
  values (p_accountant, owed, p_reference, p_admin) returning * into p;
  update commissions set payout_id = p.id where id = any(lines);
  return jsonb_build_object('ok', true, 'payout', to_jsonb(p));
end $$;

revoke all on all tables in schema accnomos from public;
revoke all on all functions in schema accnomos from public;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on all tables in schema accnomos from anon';
    execute 'revoke all on all functions in schema accnomos from anon';
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    execute 'revoke all on all tables in schema accnomos from authenticated';
    execute 'revoke all on all functions in schema accnomos from authenticated';
  end if;
  if exists (select 1 from pg_roles where rolname = 'service_role') then
    execute 'grant select, insert, update, delete on all tables in schema accnomos to service_role';
    execute 'grant execute on all functions in schema accnomos to service_role';
  end if;
end $$;

notify pgrst, 'reload schema';
