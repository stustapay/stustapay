-- migration: 8b9df804
-- requires: 7ecb5a30

create index on tse_signature (id)
where
    signature_status in ('new', 'pending');

-- the TSE monitor polls for recent signatures and failures per TSE, which must not scan the whole table
create index on tse_signature (tse_id, last_update);