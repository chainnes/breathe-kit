-- Breathe Kit Supabase / Postgres schema
-- Apply in the Supabase SQL editor when you are ready to leave local SQLite.
-- The MVP runs fully on SQLite; this file is the hosted-schema counterpart.

create extension if not exists "pgcrypto";

create table if not exists public.devices (
  device_id text primary key,
  name text not null,
  location text not null check (location in ('indoor', 'outdoor')),
  room text not null,
  firmware text,
  last_seen timestamptz
);

create table if not exists public.readings (
  id bigint generated always as identity primary key,
  device_id text not null references public.devices(device_id) on delete cascade,
  recorded_at timestamptz not null default now(),
  location text not null check (location in ('indoor', 'outdoor')),
  room text not null,
  pm25 double precision not null check (pm25 >= 0),
  pm10 double precision not null check (pm10 >= 0),
  co2 double precision not null check (co2 >= 0),
  temperature double precision not null,
  humidity double precision not null check (humidity >= 0 and humidity <= 100),
  battery double precision,
  rssi integer,
  firmware text,
  synthetic boolean not null default true,
  aqi integer not null,
  aqi_label text not null,
  aqi_slug text not null,
  dominant_pollutant text not null,
  status text not null,
  payload_json jsonb not null default '{}'::jsonb
);

create table if not exists public.alerts (
  id bigint generated always as identity primary key,
  reading_id bigint not null references public.readings(id) on delete cascade,
  device_id text not null references public.devices(device_id) on delete cascade,
  recorded_at timestamptz not null default now(),
  severity text not null,
  kind text not null,
  message text not null
);

create index if not exists readings_device_time_idx on public.readings (device_id, recorded_at desc);
create index if not exists readings_time_idx on public.readings (recorded_at desc);
create index if not exists alerts_time_idx on public.alerts (recorded_at desc);

alter table public.devices enable row level security;
alter table public.readings enable row level security;
alter table public.alerts enable row level security;

-- Demo policies: authenticated community members can read; the backend service role writes.
create policy "Public read devices" on public.devices for select using (true);
create policy "Public read readings" on public.readings for select using (true);
create policy "Public read alerts" on public.alerts for select using (true);

comment on table public.readings is 'Breathe Kit air-quality telemetry. Synthetic rows are marked synthetic=true.';
