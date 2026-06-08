import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api/v1";
const API_TIMEOUT_MS = 8000;

export const http = axios.create({
  baseURL: API_BASE_URL,
  timeout: API_TIMEOUT_MS
});

http.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.code === "ECONNABORTED") {
      error.message = "Сервер не відповідає вчасно. Перевірте, чи запущений бекенд.";
    } else if (!error.response) {
      error.message = "Немає з'єднання з сервером. Перевірте API та базу даних.";
    }
    return Promise.reject(error);
  }
);
