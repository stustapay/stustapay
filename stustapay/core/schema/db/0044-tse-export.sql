-- migration: 5b785690
-- requires: 7ecb5a30

-- One row per synchronization of a TSE's TAR export into the database.
-- The stored export of a TSE consists of its latest synchronization with status 'done' and start_offset 0
-- and all later ones with status 'done'.
create table tse_export (
    id bigint primary key generated always as identity,
    tse_id bigint not null references tse(id),
    status text not null default 'pending',
    requested_at timestamptz not null default now(),
    -- replace the stored export by a complete new one instead of appending to it
    is_full boolean not null default false,
    started_at timestamptz,
    finished_at timestamptz,
    -- position within the complete TAR export of the TSE at which the data of this synchronization begins
    start_offset bigint not null default 0,
    -- number of bytes received from the TSE during this synchronization
    n_bytes bigint not null default 0,
    -- position within the complete TAR export at which its entries end and its footer begins,
    -- the next synchronization has to continue there
    content_end bigint,
    error_message text
);

create unique index tse_export_one_active_per_tse on tse_export (tse_id) where status in ('pending', 'running');

create table tse_export_chunk (
    export_id bigint not null references tse_export(id),
    seq int not null,
    data bytea not null,
    primary key (export_id, seq)
);
