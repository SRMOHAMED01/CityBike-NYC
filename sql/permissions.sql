SELECT format('CREATE ROLE citiflow_dashboard LOGIN PASSWORD %L', :'read_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'citiflow_dashboard')
\gexec

GRANT USAGE ON SCHEMA gold, intermediate, silver TO citiflow_dashboard;
GRANT SELECT ON ALL TABLES IN SCHEMA gold TO citiflow_dashboard;
GRANT SELECT ON intermediate.station_mapping, silver.weather_hour TO citiflow_dashboard;
ALTER DEFAULT PRIVILEGES IN SCHEMA gold GRANT SELECT ON TABLES TO citiflow_dashboard;
