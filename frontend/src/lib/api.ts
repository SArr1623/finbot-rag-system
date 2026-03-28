/**
 * api.ts - Frontend API client for FinBot.
 * Handles authentication, chat, and admin operations.
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface User {
  username: string;
  role: string;
  name: string;
  department: string;
  allowed_collections: string[];
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  id?: string;
  route_name?: string;
  sources?: Source[];
  rbac_blocked?: boolean;
  rbac_message?: string;
  input_guard?: any;
  output_guard?: any;
}

export interface Source {
  document: string;
  page: number;
  section: string;
  collection: string;
  score: number;
}

export class FinBotAPI {
  private static getToken() {
    if (typeof window !== "undefined") {
      return localStorage.getItem("finbot_token");
    }
    return null;
  }

  private static getHeaders() {
    const token = this.getToken();
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
    };
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return headers;
  }

  static async login(username: string, password: string) {
    const response = await fetch(`${API_BASE_URL}/login`, {
      method: "POST",
      body: JSON.stringify({ username, password }),
      headers: { "Content-Type": "application/json" },
    });

    if (!response.ok) {
      throw new Error("Invalid credentials");
    }

    const data = await response.json();
    localStorage.setItem("finbot_token", data.access_token);
    localStorage.setItem("finbot_user", JSON.stringify({
      username: data.username,
      role: data.role,
      name: data.name,
      department: data.department,
      allowed_collections: data.allowed_collections,
    }));
    return data;
  }

  static logout() {
    localStorage.removeItem("finbot_token");
    localStorage.removeItem("finbot_user");
  }

  static getCurrentUser(): User | null {
    if (typeof window !== "undefined") {
      const user = localStorage.getItem("finbot_user");
      return user ? JSON.parse(user) : null;
    }
    return null;
  }

  static async chat(query: string, sessionId?: string) {
    const response = await fetch(`${API_BASE_URL}/chat`, {
      method: "POST",
      body: JSON.stringify({ query, session_id: sessionId }),
      headers: this.getHeaders(),
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Chat request failed");
    }

    return response.json();
  }

  static async getDocuments() {
    const response = await fetch(`${API_BASE_URL}/admin/documents`, {
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error("Failed to fetch documents");
    return response.json();
  }

  static async uploadDocument(file: File, collection: string) {
    const formData = new FormData();
    formData.append("file", file);
    formData.append("collection", collection);

    const token = this.getToken();
    const response = await fetch(`${API_BASE_URL}/admin/documents`, {
      method: "POST",
      body: formData,
      headers: {
        "Authorization": `Bearer ${token}`,
      },
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Upload failed");
    }
    return response.json();
  }

  static async deleteDocument(filename: string) {
    const response = await fetch(`${API_BASE_URL}/admin/documents/${filename}`, {
      method: "DELETE",
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error("Delete failed");
    return response.json();
  }

  static async getUsers() {
    const response = await fetch(`${API_BASE_URL}/admin/users`, {
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error("Failed to fetch users");
    return response.json();
  }

  static async createUser(userData: any) {
    const response = await fetch(`${API_BASE_URL}/admin/users`, {
      method: "POST",
      body: JSON.stringify(userData),
      headers: this.getHeaders(),
    });
    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "User creation failed");
    }
    return response.json();
  }

  static async deleteUser(username: string) {
    const response = await fetch(`${API_BASE_URL}/admin/users/${username}`, {
      method: "DELETE",
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error("User deletion failed");
    return response.json();
  }

  static async triggerIngest() {
    const response = await fetch(`${API_BASE_URL}/ingest`, {
      method: "POST",
      headers: this.getHeaders(),
    });
    if (!response.ok) throw new Error("Ingestion trigger failed");
    return response.json();
  }
}
