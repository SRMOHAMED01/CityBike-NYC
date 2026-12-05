#!/usr/bin/env sh
psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
  --set ON_ERROR_STOP=1 --set read_password="$CITIFLOW_DASHBOARD_PASSWORD" \
  --file /opt/citiflow/permissions.sql
