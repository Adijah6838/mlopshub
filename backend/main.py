from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
import psycopg
from psycopg.rows import dict_row
import pandas as pd
import pickle
import json
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

app = FastAPI(title="MLOpsHub API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_DSN = os.getenv("DATABASE_URL", "postgresql://mluser:mlpass@db:5432/mldb")
DATA_DIR = "/app/data"
MODEL_DIR = "/app/models"

class TrainRequest(BaseModel):
    model_name: str
    dataset_id: int

def train_model_task(job_id: int, model_name: str, dataset_id: int):
    # 1. Update job status to RUNNING
    with psycopg.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            cur.execute("UPDATE training_jobs SET status='RUNNING', logs='Starting training...' WHERE id=%s", (job_id,))
            conn.commit()

    try:
        # 2. Fetch dataset filename
        with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT filename FROM datasets WHERE id=%s", (dataset_id,))
                ds = cur.fetchone()
                if not ds: raise Exception("Dataset not found")
                filepath = os.path.join(DATA_DIR, ds['filename'])
                
                # Create Model Record
                cur.execute("INSERT INTO models (name, dataset_id) VALUES (%s, %s) RETURNING id", (model_name, dataset_id))
                model_id = cur.fetchone()['id']
                
                # Get current version count
                cur.execute("SELECT COUNT(*) as c FROM model_versions WHERE model_id=%s", (model_id,))
                version = cur.fetchone()['c'] + 1
                conn.commit()

        # 3. Load Data
        df = pd.read_csv(filepath)
        if 'target' not in df.columns:
            raise Exception("Dataset must contain a 'target' column.")
        
        X = df.drop('target', axis=1)
        y = df['target']
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        
        # 4. Train Model (Random Forest)
        params = {"n_estimators": 100, "max_depth": 5, "random_state": 42}
        clf = RandomForestClassifier(**params)
        clf.fit(X_train, y_train)
        
        # 5. Evaluate
        y_pred = clf.predict(X_test)
        acc = accuracy_score(y_test, y_pred)
        prec = precision_score(y_test, y_pred, average='weighted', zero_division=0)
        rec = recall_score(y_test, y_pred, average='weighted', zero_division=0)
        f1 = f1_score(y_test, y_pred, average='weighted', zero_division=0)
        cm = confusion_matrix(y_test, y_pred).tolist()

        # 6. Save Artifact
        artifact_path = os.path.join(MODEL_DIR, f"model_{model_id}_v{version}.pkl")
        with open(artifact_path, 'wb') as f:
            pickle.dump(clf, f)

        # 7. Save Results to DB
        with psycopg.connect(DB_DSN) as conn:
            with conn.cursor() as cur:
                cur.execute('''
                    INSERT INTO model_versions (model_id, version, accuracy, precision, recall, f1, confusion_matrix, parameters)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ''', (model_id, version, acc, prec, rec, f1, json.dumps(cm), json.dumps(params)))
                
                cur.execute("UPDATE training_jobs SET status='COMPLETED', logs='Training finished successfully.' WHERE id=%s", (job_id,))
                conn.commit()
                
    except Exception as e:
        with psycopg.connect(DB_DSN) as conn:
            with conn.cursor() as cur:
                cur.execute("UPDATE training_jobs SET status='FAILED', logs=%s WHERE id=%s", (str(e), job_id))
                conn.commit()

@app.get("/health")
def health(): return {"status": "ok"}

@app.post("/api/datasets/upload")
async def upload_dataset(file: UploadFile = File(...)):
    if not file.filename.endswith('.csv'):
        raise HTTPException(400, "Only CSV files are supported")
        
    filepath = os.path.join(DATA_DIR, file.filename)
    with open(filepath, "wb") as f:
        f.write(await file.read())
        
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO datasets (filename) VALUES (%s) RETURNING id", (file.filename,))
            ds_id = cur.fetchone()['id']
            conn.commit()
            
    return {"status": "success", "dataset_id": ds_id, "filename": file.filename}

@app.post("/api/train")
def start_training(req: TrainRequest, background_tasks: BackgroundTasks):
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO training_jobs (model_name, dataset_id) VALUES (%s, %s) RETURNING id", (req.model_name, req.dataset_id))
            job_id = cur.fetchone()['id']
            conn.commit()
            
    background_tasks.add_task(train_model_task, job_id, req.model_name, req.dataset_id)
    return {"status": "started", "job_id": job_id}

@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: int):
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM training_jobs WHERE id=%s", (job_id,))
            return cur.fetchone()

@app.get("/api/models")
def get_models():
    with psycopg.connect(DB_DSN, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute('''
                SELECT m.id, m.name, d.filename as dataset_name, mv.version, mv.accuracy, mv.f1, mv.deployment_status, mv.id as version_id
                FROM models m
                JOIN datasets d ON m.dataset_id = d.id
                LEFT JOIN model_versions mv ON m.id = mv.model_id
                ORDER BY mv.created_at DESC
            ''')
            return cur.fetchall()

@app.post("/api/models/versions/{version_id}/deploy")
def deploy_model(version_id: int):
    with psycopg.connect(DB_DSN) as conn:
        with conn.cursor() as cur:
            # Set other versions of the same model to STAGING/RETIRED
            cur.execute("SELECT model_id FROM model_versions WHERE id=%s", (version_id,))
            model_id = cur.fetchone()[0]
            cur.execute("UPDATE model_versions SET deployment_status='STAGING' WHERE model_id=%s", (model_id,))
            
            # Promote this version to PRODUCTION
            cur.execute("UPDATE model_versions SET deployment_status='PRODUCTION' WHERE id=%s", (version_id,))
            conn.commit()
    return {"status": "deployed"}
