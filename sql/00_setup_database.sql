-- =====================================================================
-- 00_setup_database.sql
-- Run ONCE as MySQL root (e.g. in MySQL Workbench).
-- Creates the project database and a dedicated app user.
-- Change 'CHANGE_ME' to your own password and put the same one in .env
-- =====================================================================

CREATE DATABASE IF NOT EXISTS energy_market
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'energy_app'@'localhost' IDENTIFIED BY 'CHANGE_ME';

GRANT ALL PRIVILEGES ON energy_market.* TO 'energy_app'@'localhost';
FLUSH PRIVILEGES;
