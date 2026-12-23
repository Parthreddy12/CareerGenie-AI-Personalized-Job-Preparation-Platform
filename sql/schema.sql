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
