select station_id
from {{ ref('mart_live_board') }}
group by station_id
having count(*) > 1
