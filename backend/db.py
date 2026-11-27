"""
Shared database utilities.
One connection helper + one init function that creates all 3 tables.
"""

import mysql.connector
from mysql.connector import Error as MySQLError
from config import DB_CONFIG


def get_db():
    """Return a fresh MySQL connection to the shared database."""
    return mysql.connector.connect(**DB_CONFIG)


def init_all_tables():
    """Create the database and all module tables if they don't exist."""
    try:
        # Create database if missing
        cfg_no_db = {k: v for k, v in DB_CONFIG.items() if k != "database"}
        conn = mysql.connector.connect(**cfg_no_db)
        cur  = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{DB_CONFIG['database']}`")
        conn.commit()
        cur.close()
        conn.close()

        conn = get_db()
        cur  = conn.cursor()

        # ── LVH table ────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS lvh (
                id               INT AUTO_INCREMENT PRIMARY KEY,
                patient_id       VARCHAR(100)  NOT NULL,
                doctor_name      VARCHAR(150),
                doctor_comment   TEXT,
                video_filename   VARCHAR(255),
                prediction       TINYINT(1)    NOT NULL,
                prediction_label VARCHAR(50),
                lvh_probability  FLOAT         NOT NULL,
                confidence       FLOAT,
                risk_level       VARCHAR(30),
                threshold        FLOAT,
                peak_frame       INT,
                high_act_count   INT,
                spread           VARCHAR(30),
                num_frames       INT,
                frame_importance JSON,
                top3_frames      JSON,
                xai_json         LONGTEXT,
                pdf_data         LONGBLOB,
                created_at       DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # ── CHD table ────────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS chd (
                id               INT AUTO_INCREMENT PRIMARY KEY,
                patient_id       VARCHAR(100)  NOT NULL,
                doctor_name      VARCHAR(150),
                doctor_comment   TEXT,
                gender           TINYINT(1),
                age              FLOAT,
                education        VARCHAR(50),
                current_smoker   TINYINT(1),
                cigs_per_day     FLOAT,
                bmi              FLOAT,
                bp_meds          TINYINT(1),
                prevalent_stroke TINYINT(1),
                prevalent_hyp    TINYINT(1),
                diabetes         TINYINT(1),
                sys_bp           FLOAT,
                dia_bp           FLOAT,
                pulse            FLOAT,
                tot_chol         FLOAT,
                glucose          FLOAT,
                prediction       TINYINT(1)    NOT NULL,
                risk_level       VARCHAR(30),
                risk_percentage  FLOAT,
                prob_low_risk    FLOAT,
                prob_high_risk   FLOAT,
                interpretation   VARCHAR(255),
                pdf_data         LONGBLOB,
                created_at       DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # ── Heart Failure table ──────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS heart_failure (
                id                       INT AUTO_INCREMENT PRIMARY KEY,
                patient_id               VARCHAR(100) NOT NULL,
                doctor_name              VARCHAR(150),
                doctor_comment           TEXT,
                age                      FLOAT,
                sex                      TINYINT(1),
                anaemia                  TINYINT(1),
                diabetes                 TINYINT(1),
                high_blood_pressure      TINYINT(1),
                ejection_fraction        FLOAT,
                creatinine_phosphokinase FLOAT,
                platelets                FLOAT,
                serum_creatinine         FLOAT,
                serum_sodium             FLOAT,
                prediction               TINYINT(1)   NOT NULL,
                risk_level               VARCHAR(30),
                probability              FLOAT,
                pdf_data                 LONGBLOB,
                created_at               DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        # ── Users table ──────────────────────────────────────
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id              INT AUTO_INCREMENT PRIMARY KEY,
                full_name       VARCHAR(150)  NOT NULL,
                email           VARCHAR(200)  NOT NULL UNIQUE,
                password_hash   VARCHAR(255)  NOT NULL,
                role            ENUM('patient','doctor') NOT NULL,
                patient_id      VARCHAR(100)  UNIQUE,
                specialization  VARCHAR(100),
                created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)

        conn.commit()
        cur.close()
        conn.close()
        print("✅ MySQL — all tables ready (users, lvh, chd, heart_failure)")

    except MySQLError as e:
        print(f"⚠️  MySQL init warning: {e}")