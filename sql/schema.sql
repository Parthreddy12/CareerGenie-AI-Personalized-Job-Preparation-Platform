-- CareerGenie AI - Complete MySQL Relational Schema
-- Database name: CareerGenie
-- Run in MySQL Workbench / CLI, or let the Flask app create missing tables automatically.

CREATE DATABASE IF NOT EXISTS CareerGenie
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE CareerGenie;

-- =========================================================================
-- 1. CORE REQUIRED TABLES
-- =========================================================================

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    username VARCHAR(50) NOT NULL,
    email VARCHAR(160) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_users_username (username),
    UNIQUE KEY uniq_users_email (email)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS resume_analysis (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    resume_filename VARCHAR(255) NOT NULL,
    ats_score INT NOT NULL,
    resume_rating VARCHAR(40) NOT NULL DEFAULT '',
    analysis_feedback LONGTEXT NOT NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_ra_user_date (user_id, uploaded_at),
    CONSTRAINT fk_ra_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS aptitude_scores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    total_questions INT NOT NULL,
    correct_answers INT NOT NULL,
    score DECIMAL(6,2) NOT NULL,
    percentage DECIMAL(5,2) NOT NULL,
    category VARCHAR(32) NOT NULL DEFAULT 'mixed',
    difficulty VARCHAR(16) NOT NULL DEFAULT 'easy',
    test_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_apt_user_date (user_id, test_date),
    CONSTRAINT fk_apt_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS coding_scores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    problems_attempted INT NOT NULL DEFAULT 0,
    problems_solved INT NOT NULL DEFAULT 0,
    score DECIMAL(6,2) NOT NULL,
    percentage DECIMAL(5,2) NOT NULL,
    difficulty_level VARCHAR(20) NOT NULL DEFAULT 'Easy',
    problem_id VARCHAR(40) NOT NULL DEFAULT '',
    verdict VARCHAR(30) NOT NULL DEFAULT '',
    submission_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_cs_user_date (user_id, submission_date),
    CONSTRAINT fk_cs_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS interview_scores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    interview_type VARCHAR(30) NOT NULL DEFAULT 'adaptive',
    role VARCHAR(120) NOT NULL DEFAULT '',
    technical_score DECIMAL(5,1) NOT NULL DEFAULT 0,
    communication_score DECIMAL(5,1) NOT NULL DEFAULT 0,
    confidence_score DECIMAL(5,1) NOT NULL DEFAULT 0,
    overall_score DECIMAL(5,1) NOT NULL DEFAULT 0,
    feedback LONGTEXT NOT NULL,
    interview_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_is_user_date (user_id, interview_date),
    CONSTRAINT fk_is_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS job_applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    external_job_id VARCHAR(128) NOT NULL,
    company_name VARCHAR(120) NOT NULL,
    job_title VARCHAR(255) NOT NULL,
    job_location VARCHAR(160) NOT NULL DEFAULT 'India',
    job_type VARCHAR(40) NOT NULL DEFAULT 'Not stated',
    work_mode VARCHAR(40) NOT NULL DEFAULT 'Not stated',
    experience VARCHAR(40) NOT NULL DEFAULT 'Not stated',
    salary VARCHAR(80) NOT NULL DEFAULT 'Not published',
    application_status VARCHAR(20) NOT NULL DEFAULT 'saved',
    job_url TEXT NOT NULL,
    skills_json TEXT NOT NULL,
    description TEXT NOT NULL,
    notes TEXT NOT NULL,
    is_sample TINYINT NOT NULL DEFAULT 0,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uniq_ja_user_job (user_id, external_job_id),
    INDEX idx_ja_user_status (user_id, application_status),
    CONSTRAINT fk_ja_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- =========================================================================
-- 2. SUPPORTING MODULE TABLES (linked by the same users.id)
-- =========================================================================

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
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    INDEX idx_isess_user (user_id, created_at)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    INDEX idx_ians_session (session_id),
    CONSTRAINT fk_ians_session FOREIGN KEY (session_id) REFERENCES interview_sessions(id) ON DELETE CASCADE
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
    percentage DOUBLE NULL,
    INDEX idx_aa_user (user_id, status)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS cc_submissions (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(64) NOT NULL,
    problem_id VARCHAR(40) NOT NULL,
    language VARCHAR(10) NOT NULL,
    code MEDIUMTEXT NOT NULL,
    verdict VARCHAR(30) NOT NULL,
    passed INT NOT NULL,
    total INT NOT NULL,
    created_at DOUBLE NOT NULL,
    INDEX idx_cc_user (user_id, created_at)
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS jobprep_profiles (
    user_id VARCHAR(64) PRIMARY KEY,
    skills_json TEXT NOT NULL,
    education VARCHAR(200) NOT NULL DEFAULT '',
    experience_years DOUBLE NOT NULL DEFAULT 0,
    preferred_role VARCHAR(120) NOT NULL DEFAULT '',
    preferred_location VARCHAR(120) NOT NULL DEFAULT '',
    updated_at DOUBLE NOT NULL
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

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
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
