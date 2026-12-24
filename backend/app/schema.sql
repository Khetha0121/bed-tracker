drop table if exists claims, scheme_rows;
create table claims (
  id serial primary key,
  source text not null,
  as_of date,
  metric text not null,
  value integer not null check (value >= 0),
  url text not null,
  verified boolean not null
);
create table scheme_rows (
  id serial primary key,
  key text not null,
  name text not null,
  beds integer,
  status text not null,
  source_url text not null
);
