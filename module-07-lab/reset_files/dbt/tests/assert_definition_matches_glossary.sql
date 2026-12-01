-- A singular test: it fails when it returns rows. Every row of the model must carry the definition version that the
-- project variables declare. The pipeline's consistency stage then compares that version with the glossary.
select customer_key, definition_version
from {{ ref('customer_status') }}
where definition_version <> {{ var('active_definition_version') }}
