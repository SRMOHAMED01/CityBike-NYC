select donor_id, receiver_id
from {{ ref('mart_rebalancing') }}
group by donor_id, receiver_id
having count(*) > 1
