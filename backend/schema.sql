CREATE TABLE datasets (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    uploaded_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE models (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    dataset_id INT REFERENCES datasets(id)
);

CREATE TABLE model_versions (
    id SERIAL PRIMARY KEY,
    model_id INT REFERENCES models(id),
    version INT NOT NULL,
    accuracy FLOAT,
    precision FLOAT,
    recall FLOAT,
    f1 FLOAT,
    confusion_matrix JSONB,
    parameters JSONB,
    deployment_status VARCHAR(50) DEFAULT 'STAGING', -- STAGING, PRODUCTION, RETIRED
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE training_jobs (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(100),
    dataset_id INT REFERENCES datasets(id),
    status VARCHAR(50) DEFAULT 'PENDING', -- PENDING, RUNNING, COMPLETED, FAILED
    logs TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
