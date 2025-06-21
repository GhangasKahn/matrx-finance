import { useState, useRef, useEffect } from 'react';
import axios from 'axios';
import './styles/matrix.css';
import { motion } from 'framer-motion';

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL });

export default function App() {
const [txns, setTxns] = useState([]);
const [rec, setRec] = useState(null);
const fileRef = useRef(null);

useEffect(() => { fetchData(); }, []);
async function fetchData() {
const [t, r] = await Promise.all([api.get('/transactions'), api.get('/recommendations')]);
setTxns(t.data);
setRec(r.data);
}
async function onUpload(e) {
const f = e.target.files[0];
const fd = new FormData(); fd.append('file', f);
await api.post('/transactions/import', fd);
fetchData();
}

return ( <div className="matrix-container"> <h1 className="glitch" data-text="MATRIX FINANCE">MATRIX FINANCE</h1> <input type="file" ref={fileRef} onChange={onUpload} />
{rec && <div>Invest ${rec.amount} into {rec.asset}</div>} <table>{txns.map(t=><tr key={t.id}><td>{t.date}</td><td>{t.description}</td><td>{t.amount}</td></tr>)}</table> </div>
);
}
