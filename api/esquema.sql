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
-- Estados de pago presentados. Los agentes detectan aquí los atrasos; no cambian la caja.
create table if not exists bunker.cobros (
  proyecto text not null references bunker.proyectos on delete cascade,
  id text not null, monto numeric not null check (monto > 0), presentado date not null,
  pago_anunciado date check (pago_anunciado >= presentado), pagado date check (pagado >= presentado),
  contratista text, compra_partida text,
  dias_consultados int,  -- último atraso que ya vio el Consejero
  primary key (proyecto, id));
-- Solo si falta: alterar bloquea la tabla aunque la columna ya exista, y recargar con pedidos en curso quedaba esperando.
do $$ begin
  if not exists (select from pg_attribute where attrelid = 'bunker.cobros'::regclass and attname = 'cita') then
    alter table bunker.cobros add column cita text;  -- frase del correo que anunció la fecha
  end if;
end $$;

-- Registro de acciones: solo se agrega. Sin referencia a proyectos, para que recargar una obra no lo borre ni choque con él.
create table if not exists bunker.acciones (
  id bigint generated always as identity primary key,
  cuando timestamptz not null default now(),
  persona text, verificada boolean not null, -- verificada: la persona salió de una llave
  accion text not null, proyecto text,
  resultado text not null check (resultado in ('hecho','negado','fallido')), detalle text);
create or replace function bunker.solo_agregar() returns trigger language plpgsql as $$
begin raise exception 'bunker.acciones solo admite agregar filas'; end $$;
-- Solo si falta: crearlo bloquea la tabla, y una recarga en espera frenaría el registro de las demás obras.
do $$ begin
  if not exists (select from pg_trigger where tgrelid = 'bunker.acciones'::regclass and tgname = 'solo_agregar') then
    create trigger solo_agregar before update or delete or truncate on bunker.acciones
      for each statement execute function bunker.solo_agregar();
  end if;
end $$;

-- Empresas, personas y sesiones. Solo se usan con BUNKER_LOGIN=1 (api/sesiones.py). De la clave y del token se guarda el hash.
create table if not exists bunker.empresas (
  id text primary key check (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'), nombre text not null);
create table if not exists bunker.usuarios (
  correo text primary key check (correo = lower(correo)), persona text not null,
  rol text not null check (rol in ('ve','propone','aprueba')),
  empresa text not null references bunker.empresas, clave text not null);
create unique index if not exists usuarios_persona on bunker.usuarios (empresa, lower(persona)); -- el nombre firma las acciones
create table if not exists bunker.sesiones (
  token text primary key, correo text not null references bunker.usuarios on delete cascade,
  creada timestamptz not null default now(), vence timestamptz not null);
create table if not exists bunker.intentos (correo text not null, cuando timestamptz not null default now());
-- Solo si faltan: alterar bloquea la tabla aunque la columna ya exista.
do $$ begin
  if not exists (select from pg_attribute where attrelid = 'bunker.proyectos'::regclass and attname = 'empresa') then
    alter table bunker.proyectos add column empresa text references bunker.empresas;
  end if;
  if not exists (select from pg_attribute where attrelid = 'bunker.acciones'::regclass and attname = 'empresa') then
    alter table bunker.acciones add column empresa text;  -- de quién hizo la acción; sin referencia, para que nada la borre
  end if;
end $$;
