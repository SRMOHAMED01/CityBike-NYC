select month
from {{ ref('mart_monthly_usage') }}
group by month
having count(*) > 1
