-- Cobranza del contratista. Esquema propio: no lee ni toca las obras de bunker.*
create schema if not exists bunker_cobranza;
create table if not exists bunker_cobranza.empresas (
  id text primary key, nombre text not null, caja_inicial bigint not null);  -- pesos
create table if not exists bunker_cobranza.facturas (
  empresa text not null references bunker_cobranza.empresas on delete cascade, id text not null,
  cliente text not null, monto bigint not null check (monto > 0), vence date not null,
  comprometida date, primary key (empresa, id));
create table if not exists bunker_cobranza.compromisos (
  empresa text not null references bunker_cobranza.empresas on delete cascade, id text not null,
  tipo text not null, monto bigint not null check (monto > 0), vence date not null, primary key (empresa, id));
-- La cartola. Un movimiento entra una sola vez. Sin documento: suma a la caja y queda por identificar.
create table if not exists bunker_cobranza.movimientos (
  empresa text not null references bunker_cobranza.empresas on delete cascade, id text not null,
  fecha date not null, glosa text not null, monto bigint not null check (monto <> 0),
  documento text, primary key (empresa, id));
create table if not exists bunker_cobranza.avisos (
  id bigint generated always as identity primary key,
  empresa text not null references bunker_cobranza.empresas on delete cascade,
  dia date not null, resumen jsonb not null, caso jsonb not null, mensaje text not null,
  estado text not null default 'pendiente' check (estado in ('pendiente','aprobado','editado','rechazado','reemplazado','cerrado')),
  decidido_por text, decidido_dia date, motivo text);
create table if not exists bunker_cobranza.registro (
  id bigint generated always as identity primary key, cuando timestamptz not null default now(),
  empresa text not null, dia date not null, quien text not null, hizo text not null);
