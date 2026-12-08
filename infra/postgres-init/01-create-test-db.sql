-- Runs once when the PostgreSQL volume is first created (L-001).
-- Integration tests use lakshmi_test and refuse any database not ending in _test.
CREATE DATABASE lakshmi_test OWNER lakshmi;
