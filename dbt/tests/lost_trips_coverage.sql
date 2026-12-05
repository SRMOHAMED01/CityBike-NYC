select *
from {{ ref('mart_lost_trips') }}
where monitoring_minutes > 60
    or observed_minutes > monitoring_minutes
    or empty_minutes > observed_minutes
    or profiled_empty_minutes > empty_minutes
    or estimated_lost_trips < 0
