select * from {{ source('operational_gold', 'monthly_usage') }}
