select * from {{ source('operational_gold', 'lost_trips') }}
