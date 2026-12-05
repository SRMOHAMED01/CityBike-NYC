select * from {{ source('operational_gold', 'rebalancing') }}
