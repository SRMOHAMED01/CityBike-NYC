select station_key, hour_utc
from {{ ref('mart_lost_trips') }}
group by station_key, hour_utc
having count(*) > 1
