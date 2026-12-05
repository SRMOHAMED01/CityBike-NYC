select weekday, hour
from {{ ref('mart_weather_impact') }}
group by weekday, hour
having count(*) > 1
