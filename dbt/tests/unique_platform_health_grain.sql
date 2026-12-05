select endpoint
from {{ ref('mart_platform_health') }}
group by endpoint
having count(*) > 1
