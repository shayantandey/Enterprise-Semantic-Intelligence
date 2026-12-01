-- One row for every customer on the customer master, with its status under the approved definition of an active customer.
-- The window comes from the project variable active_window_quarters, so the definition is written in one place.
{{ config(
    materialized='table',
    grants={'select': ['dom_customer']},
    post_hook=[
      "ALTER TABLE {{ this }} ENABLE ROW LEVEL SECURITY",
      "CREATE POLICY region_scope ON {{ this }} FOR SELECT USING (region IN (SELECT region FROM wh.user_regions WHERE username = current_user))"
    ]
) }}

with last_invoice as (
    select i.customer_key, max(q.seq) as last_seq
    from {{ source('wh', 'invoices') }} i
    join {{ source('wh', 'dim_quarter') }} q using (quarter)
    group by 1
),
latest as (
    select max(seq) as max_seq from {{ source('wh', 'dim_quarter') }}
)
select
    c.customer_key,
    c.customer_name,
    c.country,
    d.region,
    c.segment,
    (select quarter from {{ source('wh', 'dim_quarter') }} q where q.seq = l.last_seq) as last_invoice_quarter,
    case when l.last_seq > latest.max_seq - {{ var('active_window_quarters') }} then 'active' else 'dormant' end as status,
    {{ var('active_definition_version') }}::int as definition_version
from {{ source('wh', 'dim_customer') }} c
join {{ source('wh', 'dim_country') }} d using (country)
left join last_invoice l using (customer_key)
cross join latest
