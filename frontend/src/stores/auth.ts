import { defineStore } from "pinia";

import { http } from "../api/http";

export interface UserRole {
  id: number;
  role_name: string;
  description?: string | null;
}

export interface User {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  created_at: string;
  role: UserRole;
}

interface AuthState {
  token: string | null;
  user: User | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({
    token: localStorage.getItem("access_token"),
    user: null
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token)
  },
  actions: {
    async initAuth() {
      if (!this.token) {
        return;
      }
      try {
        await this.fetchMe();
      } catch {
        this.logout();
      }
    },
    async login(username: string, password: string) {
      const formData = new URLSearchParams();
      formData.set("username", username);
      formData.set("password", password);

      const response = await http.post<{ access_token: string; token_type: string }>(
        "/auth/login",
        formData,
        {
          headers: {
            "Content-Type": "application/x-www-form-urlencoded"
          }
        }
      );

      this.token = response.data.access_token;
      localStorage.setItem("access_token", this.token);
      await this.fetchMe();
    },
    async loginWithGoogle(credential: string) {
      const response = await http.post<{ access_token: string; token_type: string }>("/auth/google", {
        credential
      });

      this.token = response.data.access_token;
      localStorage.setItem("access_token", this.token);
      await this.fetchMe();
    },
    async loginWithGoogleEmail(email: string) {
      const response = await http.post<{ access_token: string; token_type: string }>("/auth/google/email", {
        email
      });

      this.token = response.data.access_token;
      localStorage.setItem("access_token", this.token);
      await this.fetchMe();
    },
    async fetchMe() {
      const response = await http.get<User>("/auth/me");
      this.user = response.data;
    },
    logout() {
      this.token = null;
      this.user = null;
      localStorage.removeItem("access_token");
    }
  }
});
