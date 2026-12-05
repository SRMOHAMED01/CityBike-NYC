select origin_id, destination_id
from {{ ref('mart_busiest_routes') }}
group by origin_id, destination_id
having count(*) > 1
