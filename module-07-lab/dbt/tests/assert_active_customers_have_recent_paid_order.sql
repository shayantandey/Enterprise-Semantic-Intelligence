-- A singular test: it fails when it returns rows. An active customer must have a paid order inside the window, counted
-- straight from the paid orders, without going through the model's own logic.
with recent as (
    select distinct customer_key
    from {{ source('m07', 'paid_orders') }}
    where order_date <= date '{{ var("as_of_date") }}'
      and order_date > date '{{ var("as_of_date") }}' - interval '{{ var("active_window_months") }} months'
)
select s.customer_key
from {{ ref('customer_status') }} s
left join recent r using (customer_key)
where (s.status = 'active') <> (r.customer_key is not null)
