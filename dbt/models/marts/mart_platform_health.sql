select * from {{ source('operational_gold', 'platform_health') }}
