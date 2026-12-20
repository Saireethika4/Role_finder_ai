-- Run once as the project owner in a new database.
begin;
create schema role_finder;
revoke all on schema role_finder from public;
create table role_finder.directory (
    id bigint generated always as identity primary key,
    name varchar(255) not null,
    company_name varchar(255) not null,
    actual_title varchar(255) not null,
    checked_date date not null default current_date,
    published boolean not null default false
);
create role finder_reader login;
grant usage on schema role_finder to finder_reader;
create view role_finder.published_people as
    select id, name, company_name, actual_title, checked_date
    from role_finder.directory where published;
grant select on role_finder.published_people to finder_reader;
alter role finder_reader set statement_timeout = '5s';
alter role finder_reader set default_transaction_read_only = on;
commit;
