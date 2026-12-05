select station_key, weekday, hour
from {{ ref('mart_demand_patterns') }}
group by station_key, weekday, hour
having count(*) > 1
