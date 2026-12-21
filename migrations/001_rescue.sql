-- Run once via scripts/migrate.py. Never grant browser roles direct access.
create table public.ndr_cases (
    id uuid primary key,
    tenant text not null,
    ndr text not null,
    shipment text not null,
    rev integer not null default 0,
    phase text not null,
    owner text not null check (owner in ('bot','desk')),
    due_at timestamptz,
    created_at timestamptz not null default now(),
    modified_at timestamptz not null default now(),
    envelope text not null,
    unique (tenant, ndr)
);
-- A fresh incident cannot run alongside an unfinished booking on the same AWB.
create unique index ndr_active_shipment on public.ndr_cases(tenant,shipment)
    where phase not in ('scheduled','returned','closed','updated','prepaid','opted_out');
create index ndr_queue on public.ndr_cases(tenant,modified_at desc);
create index ndr_jobs on public.ndr_cases(due_at) where due_at is not null;

create table public.ndr_suppression (
    tenant text not null, contact text not null, primary key(tenant,contact)
);
create table public.ndr_quotas (
    fingerprint text primary key, hits timestamptz[] not null default '{}',
    pause_until timestamptz
);
create table public.ndr_scans (
    tenant text primary key, page integer not null default 1,
    started_at timestamptz not null default now(),
    next_run timestamptz not null default now()
);
alter table public.ndr_cases enable row level security;
alter table public.ndr_suppression enable row level security;
alter table public.ndr_quotas enable row level security;
alter table public.ndr_scans enable row level security;
revoke all on public.ndr_cases, public.ndr_suppression, public.ndr_quotas,
    public.ndr_scans from public, anon, authenticated;
grant select,insert,update on public.ndr_cases, public.ndr_suppression, public.ndr_quotas,
    public.ndr_scans to service_role;

-- Reserve before every HTTP attempt. Serialize decisions for one API key.
create function public.ndr_reserve(fingerprint_in text, ceiling_in int, pause_in int default 0)
returns boolean language plpgsql security invoker set search_path = '' as $$
declare
    samples timestamptz[];
    paused timestamptz;
    moment timestamptz;
begin
    insert into public.ndr_quotas(fingerprint) values(fingerprint_in)
        on conflict do nothing;
    select hits, pause_until into samples, paused from public.ndr_quotas
        where fingerprint = fingerprint_in for update;
    moment := clock_timestamp();
    if pause_in > 0 then
        update public.ndr_quotas set pause_until =
            greatest(paused, moment + make_interval(secs => pause_in))
            where fingerprint = fingerprint_in;
        return false;
    end if;
    samples := array(select t from unnest(samples) as t where t > moment - interval '60 seconds');
    if paused > moment or cardinality(samples) >= least(ceiling_in, 30) then
        return false;
    end if;
    update public.ndr_quotas set hits = array_append(samples, moment)
        where fingerprint = fingerprint_in;
    return true;
end $$;
revoke all on function public.ndr_reserve(text,int,int) from public,anon,authenticated;
grant execute on function public.ndr_reserve(text,int,int) to service_role;
notify pgrst, 'reload schema';
