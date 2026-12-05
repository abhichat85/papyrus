-- Papyrus Dev private beta: schema.
-- The four Auth.js tables match the documented Postgres adapter schema
-- (users.id is SERIAL); the plan's columns are added to users.

create table if not exists schema_migrations (
  version text primary key,
  applied_at timestamptz default now()
);

create table verification_token (
  identifier text not null,
  expires timestamptz not null,
  token text not null,
  primary key (identifier, token)
);

create table users (
  id serial primary key,
  name varchar(255),
  email varchar(255),
  "emailVerified" timestamptz,
  image text,
  plan text not null default 'free',
  created_at timestamptz not null default now(),
  paddle_customer_id text,
  paddle_subscription_id text,
  subscription_status text,
  current_period_end timestamptz
);

create table accounts (
  id serial primary key,
  "userId" integer not null references users (id) on delete cascade,
  type varchar(255) not null,
  provider varchar(255) not null,
  "providerAccountId" varchar(255) not null,
  refresh_token text,
  access_token text,
  expires_at bigint,
  id_token text,
  scope text,
  session_state text,
  token_type text
);

create table sessions (
  id serial primary key,
  "userId" integer not null references users (id) on delete cascade,
  expires timestamptz not null,
  "sessionToken" varchar(255) not null
);

create table api_keys (
  id uuid primary key default gen_random_uuid(),
  user_id integer not null references users (id) on delete cascade,
  name text not null,
  prefix text not null,
  key_hash text unique not null,
  created_at timestamptz not null default now(),
  last_used_at timestamptz,
  revoked_at timestamptz
);
create index api_keys_user_id_idx on api_keys (user_id);

create table usage_periods (
  user_id integer not null references users (id) on delete cascade,
  period_start date not null,
  period_end date not null,
  pages int not null default 0,
  requests int not null default 0,
  primary key (user_id, period_start)
);

create table usage_events (
  id bigserial primary key,
  user_id integer not null references users (id) on delete cascade,
  key_id uuid,
  at timestamptz not null default now(),
  endpoint text,
  format text,
  bytes int,
  pages int,
  duration_ms int,
  status int
);
create index usage_events_user_at_idx on usage_events (user_id, at desc);
create index usage_events_at_idx on usage_events (at);

-- Emails are stored lower-cased.
create table invites (
  email text primary key check (email = lower(email)),
  invited_at timestamptz default now(),
  note text
);

create table access_requests (
  id bigserial primary key,
  user_id integer references users (id) on delete set null,
  email text not null,
  monthly_pages int,
  note text,
  created_at timestamptz default now()
);

-- Unused until P1.
create table paddle_events (
  id text primary key,
  processed_at timestamptz default now()
);
