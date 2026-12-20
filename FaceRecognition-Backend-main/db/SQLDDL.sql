-- Fresh empty M5 database only. Do not run over an existing M3/M4 schema.
BEGIN;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE tenants (
 id SERIAL PRIMARY KEY, tenant_code VARCHAR(64) UNIQUE NOT NULL,
 name VARCHAR(200) NOT NULL, shift_start TIME NOT NULL DEFAULT '08:00',
 shift_end TIME NOT NULL DEFAULT '17:00'
);
CREATE TABLE users (
 id SERIAL PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 username VARCHAR(100) NOT NULL, password_hash TEXT NOT NULL,
 UNIQUE (tenant_id, username)
);
CREATE TABLE devices (
 device_id VARCHAR(50) PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 description TEXT, created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE students (
 student_id VARCHAR(50) PRIMARY KEY, full_name VARCHAR(100) NOT NULL,
 face_vector vector(512), tenant_id INTEGER NOT NULL REFERENCES tenants(id),
 created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX students_cosine_hnsw ON students USING hnsw (face_vector vector_cosine_ops);
CREATE INDEX students_tenant_idx ON students(tenant_id);
CREATE TABLE attendance_logs (
 id SERIAL PRIMARY KEY, student_id VARCHAR(50) REFERENCES students(student_id) ON DELETE CASCADE,
 device_id VARCHAR(50), similarity FLOAT, tenant_id INTEGER REFERENCES tenants(id),
 attendance_type VARCHAR(20) DEFAULT 'check_in', status VARCHAR(20) DEFAULT 'on_time',
 checked_in_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP, date DATE DEFAULT CURRENT_DATE
);
CREATE INDEX attendance_tenant_date_idx ON attendance_logs(tenant_id, date);
COMMIT;
