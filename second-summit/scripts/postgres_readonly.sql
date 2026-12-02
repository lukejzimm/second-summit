-- Run in pgAdmin as the ADMIN user, connected to the shop database.
-- The website only reads, so remove the write permissions granted earlier.
REVOKE INSERT, UPDATE ON ALL TABLES IN SCHEMA public FROM shop_app;
REVOKE USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public FROM shop_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO shop_app;

-- Evidence for your slides: every row should show only SELECT.
SELECT table_name, privilege_type
FROM information_schema.role_table_grants
WHERE grantee = 'shop_app'
ORDER BY table_name, privilege_type;
