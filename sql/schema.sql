-- CareerGenie AI - Unified MySQL reference schema (optional).
-- By default, the unified server uses SQLite (backend/careergenie.db) automatically
-- with zero external setup. Set INTERVIEW_STORAGE=mysql and DB_* in .env to use MySQL.

CREATE TABLE IF NOT EXISTS interview_sessions (
    id CHAR(36) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    role VARCHAR(120) NOT NULL,
    level VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    overall_score DECIMAL(5,1) NULL,
    total_questions INT NOT NULL DEFAULT 0,
    state_json LONGTEXT NOT NULL,
    report_json LONGTEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL,
    INDEX idx_user (user_id, created_at)
) CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS interview_answers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id CHAR(36) NOT NULL,
    q_index INT NOT NULL,
    difficulty TINYINT NOT NULL,
    topic VARCHAR(120),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    input_mode VARCHAR(10),
    score DECIMAL(3,1) NOT NULL,
    verdict VARCHAR(12) NOT NULL,
    evaluation_json TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_session (session_id),
    CONSTRAINT fk_ia_session FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS user_resumes (
    user_id VARCHAR(64) PRIMARY KEY,
    original_filename VARCHAR(255),
    candidate_name VARCHAR(120),
    email VARCHAR(120),
    skills_json TEXT NOT NULL,
    education_json TEXT NOT NULL,
    experience_json TEXT NOT NULL,
    projects_json TEXT NOT NULL,
    certifications_json TEXT NOT NULL,
    summary TEXT,
    ats_score INT NULL,
    rating VARCHAR(40),
    recommended_roles_json TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS aptitude_attempts (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    category VARCHAR(16) NOT NULL,
    difficulty VARCHAR(8) NOT NULL,
    question_ids TEXT NOT NULL,
    answers TEXT NOT NULL,
    marked TEXT NOT NULL,
    started_at DOUBLE NOT NULL,
    duration INT NOT NULL,
    status VARCHAR(10) NOT NULL,
    submitted_at DOUBLE NULL,
    time_taken INT NULL,
    total INT NULL,
    correct INT NULL,
    percentage DOUBLE NULL
) CHARACTER SET utf8mb4;
<<<<<<< HEAD

CREATE TABLE IF NOT EXISTS jobprep_profiles (
    user_id VARCHAR(64) PRIMARY KEY,
    skills_json TEXT NOT NULL,
    education VARCHAR(200) NOT NULL DEFAULT '',
    experience_years DOUBLE NOT NULL DEFAULT 0,
    preferred_role VARCHAR(120) NOT NULL DEFAULT '',
    preferred_location VARCHAR(120) NOT NULL DEFAULT '',
    updated_at DOUBLE NOT NULL
) CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS jobprep_saved_jobs (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    job_id VARCHAR(128) NOT NULL,
    title VARCHAR(255) NOT NULL,
    company VARCHAR(120) NOT NULL,
    location VARCHAR(160) NOT NULL,
    job_type VARCHAR(40) NOT NULL DEFAULT '',
    work_mode VARCHAR(40) NOT NULL DEFAULT '',
    experience VARCHAR(40) NOT NULL DEFAULT '',
    salary VARCHAR(80) NOT NULL DEFAULT '',
    url TEXT NOT NULL,
    skills_json TEXT NOT NULL,
    description TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'saved',
    notes TEXT NOT NULL,
    is_sample TINYINT NOT NULL DEFAULT 0,
    created_at DOUBLE NOT NULL,
    updated_at DOUBLE NOT NULL,
    UNIQUE KEY uniq_user_job (user_id, job_id),
    INDEX idx_jps_user (user_id, updated_at)
) CHARACTER SET utf8mb4;

CREATE TABLE IF NOT EXISTS jobprep_match_history (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    skills_json TEXT NOT NULL,
    preferred_role VARCHAR(120) NOT NULL DEFAULT '',
    preferred_location VARCHAR(120) NOT NULL DEFAULT '',
    experience_years DOUBLE NOT NULL DEFAULT 0,
    matches_count INT NOT NULL DEFAULT 0,
    top_match_title VARCHAR(255) NOT NULL DEFAULT '',
    top_match_score INT NULL,
    is_sample TINYINT NOT NULL DEFAULT 0,
    created_at DOUBLE NOT NULL,
    INDEX idx_jpm_user (user_id, created_at)
) CHARACTER SET utf8mb4;
=======
>>>>>>> deee3b06782f399e018081ac3fe2da1eaae36aab
