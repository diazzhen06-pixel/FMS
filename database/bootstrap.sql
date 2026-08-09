-- RMMC-MI Facility Maintenance System
-- Database bootstrap for MariaDB 10.4+ / MySQL 8.0+
--
-- This file intentionally creates only the database. Django migrations are the
-- single source of truth for tables, indexes, and foreign-key constraints.

CREATE DATABASE IF NOT EXISTS rmmc_facility_system
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

