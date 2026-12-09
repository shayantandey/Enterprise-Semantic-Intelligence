-- One row for every ERP billing account, with its status under the approved definition of an active customer.
-- The window and the as-of date come from the project variables, so the definition is written in one place.
{{ config(
    materialized='table',
    grants={'select': ['m07_dom_customer']},
    post_hook=[
      "ALTER TABLE {{ this }} ENABLE ROW LEVEL SECURITY",
      "CREATE POLICY region_scope ON {{ this }} FOR SELECT USING (region IN (SELECT region FROM m07.user_regions WHERE 'm07_' || username = current_user))"
    ]
) }}

with last_paid as (
    select customer_key, max(order_date) as last_paid_order
    from {{ source('m07', 'paid_orders') }}
    where order_date <= date '{{ var("as_of_date") }}'
    group by 1
)
select
    c.customer_key,
    c.customer_name,
    c.state,
    c.region,
    l.last_paid_order,
    case when l.last_paid_order > date '{{ var("as_of_date") }}' - interval '{{ var("active_window_months") }} months'
         then 'active' else 'dormant' end as status,
    {{ var('active_definition_version') }}::int as definition_version
from {{ source('m07', 'customer_accounts') }} c
left join last_paid l using (customer_key)
