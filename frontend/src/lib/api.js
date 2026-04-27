import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API_BASE = `${BACKEND_URL}/api`;
export const ASSETS_BASE = BACKEND_URL;

export const api = axios.create({
    baseURL: API_BASE,
    timeout: 180000,
});

export async function createExtraction({ file, subject, topic, difficulty, year, source, useLlm = true }) {
    const form = new FormData();
    form.append("file", file);
    if (subject) form.append("subject", subject);
    if (topic) form.append("topic", topic);
    if (difficulty) form.append("difficulty", difficulty);
    if (year) form.append("year", year);
    if (source) form.append("source", source);
    form.append("use_llm", String(useLlm));

    const res = await api.post("/extractions", form, {
        headers: { "Content-Type": "multipart/form-data" },
    });
    return res.data;
}

export async function listExtractions() {
    const res = await api.get("/extractions");
    return res.data;
}

export async function getExtraction(id) {
    const res = await api.get(`/extractions/${id}`);
    return res.data;
}

export async function deleteExtraction(id) {
    const res = await api.delete(`/extractions/${id}`);
    return res.data;
}

export async function patchExtraction(id, payload) {
    const res = await api.patch(`/extractions/${id}`, payload);
    return res.data;
}

export function downloadUrl(id) {
    return `${API_BASE}/extractions/${id}/download`;
}

export function exportUrl(id, format) {
    return `${API_BASE}/extractions/${id}/export?format=${encodeURIComponent(format)}`;
}

export function resolveAssetUrl(value) {
    if (!value) return "";
    if (/^https?:\/\//.test(value)) return value;
    const clean = value.replace(/^\/+/, "");
    const path = clean.startsWith("assets/") ? clean : `assets/${clean}`;
    return `${API_BASE}/${path}`;
}