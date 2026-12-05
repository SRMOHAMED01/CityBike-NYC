select * from {{ source('operational_gold', 'live_board') }}
