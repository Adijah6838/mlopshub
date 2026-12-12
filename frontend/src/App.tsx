import { useState, useEffect } from 'react';
import axios from 'axios';

const API = 'http://localhost:8014';

function App() {
  const [datasetFile, setDatasetFile] = useState<File | null>(null);
  const [datasetMsg, setDatasetMsg] = useState('');
  const [models, setModels] = useState<any[]>([]);
  const [trainName, setTrainName] = useState('My Classifier');
  const [trainJob, setTrainJob] = useState<any>(null);
  const [datasetIds, setDatasetIds] = useState<number[]>([]);

  const fetchModels = async () => {
    const res = await axios.get(`${API}/api/models`);
    setModels(res.data);
  };

  useEffect(() => {
    fetchModels();
    // Poll models every 5s just in case a job finishes
    const interval = setInterval(fetchModels, 5000);
    return () => clearInterval(interval);
  }, []);

  const handleUpload = async () => {
    if (!datasetFile) return;
    const formData = new FormData();
    formData.append('file', datasetFile);
    try {
      const res = await axios.post(`${API}/api/datasets/upload`, formData);
      setDatasetMsg(`Uploaded! ID: ${res.data.dataset_id}`);
      setDatasetIds(prev => [...prev, res.data.dataset_id]);
    } catch (err) {
      setDatasetMsg('Upload failed');
    }
  };

  const handleTrain = async () => {
    if (datasetIds.length === 0) return alert('Upload a dataset first!');
    const dsId = datasetIds[datasetIds.length - 1]; // use latest
    
    try {
      const res = await axios.post(`${API}/api/train`, { model_name: trainName, dataset_id: dsId });
      setTrainJob({ id: res.data.job_id, status: 'PENDING' });
      
      // Poll job status
      const interval = setInterval(async () => {
        const jobRes = await axios.get(`${API}/api/jobs/${res.data.job_id}`);
        setTrainJob(jobRes.data);
        if (jobRes.data.status === 'COMPLETED' || jobRes.data.status === 'FAILED') {
          clearInterval(interval);
          fetchModels();
        }
      }, 2000);
      
    } catch (err) {
      alert('Failed to start training');
    }
  };

  const handleDeploy = async (versionId: number) => {
    await axios.post(`${API}/api/models/versions/${versionId}/deploy`);
    fetchModels();
  };

  return (
    <div style={{ padding: '20px', fontFamily: 'sans-serif', background: '#1e1e1e', color: 'white', minHeight: '100vh' }}>
      <h1>MLOpsHub</h1>
      
      <div style={{ display: 'flex', gap: '20px', marginBottom: '30px' }}>
        <div style={{ flex: 1, background: '#2d2d2d', padding: '20px', borderRadius: '8px' }}>
          <h3>1. Upload Dataset (CSV)</h3>
          <p style={{ fontSize: '12px', color: '#aaa' }}>CSV must have a 'target' column.</p>
          <input type="file" accept=".csv" onChange={e => setDatasetFile(e.target.files ? e.target.files[0] : null)} style={{ marginBottom: '10px', display: 'block' }} />
          <button onClick={handleUpload} style={{ padding: '10px 20px', background: '#007bff', color: 'white', border: 'none', cursor: 'pointer', borderRadius: '4px' }}>Upload</button>
          {datasetMsg && <p style={{ color: '#4caf50' }}>{datasetMsg}</p>}
        </div>

        <div style={{ flex: 1, background: '#2d2d2d', padding: '20px', borderRadius: '8px' }}>
          <h3>2. Train Model</h3>
          <input value={trainName} onChange={e => setTrainName(e.target.value)} placeholder="Model Name" style={{ width: '100%', padding: '10px', marginBottom: '10px', background: '#111', color: 'white', border: '1px solid #444' }} />
          <button onClick={handleTrain} style={{ padding: '10px 20px', background: '#4caf50', color: 'white', border: 'none', cursor: 'pointer', borderRadius: '4px' }}>Start Training</button>
          
          {trainJob && (
            <div style={{ marginTop: '15px', background: '#111', padding: '10px', borderRadius: '4px' }}>
              <p><strong>Job ID:</strong> {trainJob.id}</p>
              <p><strong>Status:</strong> <span style={{ color: trainJob.status === 'COMPLETED' ? '#4caf50' : trainJob.status === 'FAILED' ? '#ff6b6b' : '#ffb74d' }}>{trainJob.status}</span></p>
              {trainJob.logs && <p style={{ fontSize: '12px', color: '#aaa' }}>{trainJob.logs}</p>}
            </div>
          )}
        </div>
      </div>

      <div style={{ background: '#2d2d2d', padding: '20px', borderRadius: '8px' }}>
        <h3>Model Registry & Deployment</h3>
        <table style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse' }}>
          <thead>
            <tr style={{ borderBottom: '1px solid #555' }}>
              <th>Model Name</th><th>Version</th><th>Accuracy</th><th>F1 Score</th><th>Status</th><th>Action</th>
            </tr>
          </thead>
          <tbody>
            {models.map(m => (
              <tr key={m.version_id} style={{ borderBottom: '1px solid #333' }}>
                <td>{m.name}</td>
                <td>v{m.version}</td>
                <td>{(m.accuracy * 100).toFixed(2)}%</td>
                <td>{(m.f1 * 100).toFixed(2)}%</td>
                <td style={{ color: m.deployment_status === 'PRODUCTION' ? '#4caf50' : '#aaa' }}>{m.deployment_status}</td>
                <td>
                  {m.deployment_status !== 'PRODUCTION' && (
                    <button onClick={() => handleDeploy(m.version_id)} style={{ padding: '5px 10px', background: '#ff9800', color: 'white', border: 'none', borderRadius: '4px', cursor: 'pointer' }}>Deploy</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default App;
