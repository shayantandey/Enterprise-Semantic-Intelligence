-- A singular test: it fails when it returns rows. An active customer must have an invoice inside the window, counted
-- straight from the invoices, without going through the model's own logic.
with recent as (
    select distinct i.customer_key
    from {{ source('wh', 'invoices') }} i
    join {{ source('wh', 'dim_quarter') }} q using (quarter)
    where q.seq > (select max(seq) from {{ source('wh', 'dim_quarter') }}) - {{ var('active_window_quarters') }}
)
select s.customer_key
from {{ ref('customer_status') }} s
left join recent r using (customer_key)
where (s.status = 'active') <> (r.customer_key is not null)
