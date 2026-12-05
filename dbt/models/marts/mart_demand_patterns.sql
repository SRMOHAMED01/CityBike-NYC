select * from {{ source('operational_gold', 'demand_patterns') }}
