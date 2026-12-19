-- Motor de caja común: sirve igual para inmobiliaria, constructora o contratista.
create schema if not exists bunker;
create table if not exists bunker.proyectos (
  id text primary key, nombre text not null,
  rol text not null check (rol in ('inmobiliaria','constructora','contratista')),
  mes_inicio date not null, mes_actual int not null check (mes_actual >= 0),
  caja_inicial numeric not null, unidad text not null default 'millones CLP', nota text);
create table if not exists bunker.partidas (
  proyecto text not null references bunker.proyectos on delete cascade,
  id text not null, nombre text not null,
  sentido text not null check (sentido in ('ingreso','egreso')),
  tipo text not null, primary key (proyecto, id));
-- original: la planilla base, no se toca. proyectado: lo vigente tras cada cierre. real: null si el mes no ha cerrado.
create table if not exists bunker.flujo (
  proyecto text not null, partida text not null, mes int not null check (mes >= 1),
  original numeric not null default 0, proyectado numeric not null check (proyectado >= 0),
  real numeric check (real >= 0), primary key (proyecto, partida, mes),
  foreign key (proyecto, partida) references bunker.partidas on delete cascade);
create table if not exists bunker.supuestos (
  proyecto text not null references bunker.proyectos on delete cascade,
  id text not null, nombre text not null, unidad text not null,
  valor numeric not null, fecha date not null, fuente text not null,
  valor_hoy numeric, fecha_hoy date, fuente_hoy text, primary key (proyecto, id));
create table if not exists bunker.avisos (
  id bigint generated always as identity primary key,
  proyecto text not null references bunker.proyectos on delete cascade,
  creado timestamptz not null default now(), tipo text not null, mensaje text not null,
  propuesta jsonb, estado text not null default 'pendiente'
    check (estado in ('pendiente','aprobado','editado','rechazado')),
  decidido_por text, decidido timestamptz, motivo text,
  check ((estado = 'pendiente') = (decidido_por is null)));
