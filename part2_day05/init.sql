-- 由init容器的psql执行；出错立即退出，不继续启动Airflow。
\set ON_ERROR_STOP on

-- 只创建不存在的数据库，允许再次运行初始化。
SELECT 'CREATE DATABASE airflow'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'airflow')
\gexec
SELECT 'CREATE DATABASE tcp_homework'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'tcp_homework')
\gexec

\connect tcp_homework
BEGIN;
CREATE TABLE IF NOT EXISTS aiops_device (
    id SERIAL PRIMARY KEY, name TEXT UNIQUE NOT NULL,
    management_ip INET UNIQUE NOT NULL,
    collected_at TIMESTAMPTZ, attempted_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'pending',
    error_type TEXT NOT NULL DEFAULT '', run_id TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS aiops_tcp_established (
    id BIGSERIAL PRIMARY KEY,
    device_id INTEGER NOT NULL REFERENCES aiops_device(id),
    local_address INET NOT NULL, local_port INTEGER NOT NULL,
    foreign_address INET NOT NULL, foreign_port INTEGER NOT NULL,
    UNIQUE (device_id, local_address, local_port, foreign_address, foreign_port),
    CHECK (local_port BETWEEN 0 AND 65535),
    CHECK (foreign_port BETWEEN 0 AND 65535)
);
CREATE TABLE IF NOT EXISTS aiops_tcp_listener (
    id BIGSERIAL PRIMARY KEY,
    device_id INTEGER NOT NULL REFERENCES aiops_device(id),
    local_address INET NOT NULL CHECK (family(local_address) = 4),
    local_port INTEGER NOT NULL CHECK (local_port BETWEEN 0 AND 65535),
    UNIQUE (device_id, local_address, local_port)
);

INSERT INTO aiops_device (name, management_ip)
VALUES ('C8Kv1', '10.1.1.1'), ('C8Kv2', '10.1.1.2')
ON CONFLICT (name) DO UPDATE SET management_ip = EXCLUDED.management_ip;
COMMIT;
\echo 初始化完成：2个数据库、3张业务表、2台设备
