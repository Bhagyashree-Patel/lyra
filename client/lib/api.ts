import axios from 'axios';
import { local, supabase } from './supabase';

export const API_BASE = local ? "http://127.0.0.1:8000" : process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: `${API_BASE}/api`,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use(async (config) => {
  if (local) return config;
  const { data } = await supabase.auth.getSession();
  if (data?.session?.access_token) {
    config.headers.Authorization = `Bearer ${data.session.access_token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (!local && error.response?.status === 401) {
      await supabase.auth.signOut();
      // Dispatch a custom event that the layout can listen to
      // (avoids direct window.location usage which Next.js warns about)
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("lyra:unauthorized"));
        // Small timeout to let supabase finish, then hard redirect as fallback
        setTimeout(() => { window.location.replace("/login"); }, 100);
      }
    }
    return Promise.reject(error);
  }
);

export const researchApi = {
  startSession: async (query: string, mode = "auto", depth = "quick") => {
    const response = await api.post('/research/', {
      query, mode, depth,
    });
    return response.data; // { session_id, status }
  },
  
  getSession: async (sessionId: string) => {
    const response = await api.get(`/research/${sessionId}`);
    return response.data;
  },
  
  getSources: async (sessionId: string) => {
    const response = await api.get(`/research/${sessionId}/sources`);
    return response.data;
  },
  
  getDebate: async (sessionId: string) => {
    const response = await api.get(`/research/${sessionId}/debate`);
    return response.data;
  },
  
  getAnswer: async (sessionId: string) => {
    const response = await api.get(`/research/${sessionId}/answer`);
    return response.data;
  },

  // Combined endpoint — replaces getSources + getDebate + getAnswer (3 round trips → 1)
  getResults: async (sessionId: string) => {
    const response = await api.get(`/research/${sessionId}/results`);
    return response.data as { sources: unknown[]; debate: unknown[]; answer: unknown, chat: { role: string; content: string }[] };
  },

  // SSE stream URL - uses env variable
  getStreamUrl: (sessionId: string) => {
    const base = API_BASE;
    return `${base}/api/research/${sessionId}/stream`;
  },
  
  getChatUrl: (sessionId: string) => {
    const base = API_BASE;
    return `${base}/api/research/${sessionId}/chat`;
  },

  getAuthToken: async () => {
    if (local) return "";
    const { data } = await supabase.auth.getSession();
    return data?.session?.access_token || '';
  }
};

export default api;
