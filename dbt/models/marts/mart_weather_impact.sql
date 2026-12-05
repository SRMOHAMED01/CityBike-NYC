select * from {{ source('operational_gold', 'weather_impact') }}
