// Typed client for the Assay backend. Uses relative URLs so it works both behind the Vite
// dev proxy and when served by FastAPI in production.

export interface Project {
  id: string;
  name: string;
  created_at: string;
}

export interface Heading {
  level: number;
  text: string;
  start_char: number;
  end_char: number;
}

export interface DocStructure {
  headings: Heading[];
  pages: { page: number; start_char: number; end_char: number }[];
  tables: { start_char: number; end_char: number; note: string }[];
}

export interface DocumentMeta {
  id: string;
  project_id: string;
  filename: string;
  content_hash: string;
  mime: string;
  parser: string;
  parser_version: string;
  num_chars: number;
  structure: DocStructure;
  created_at: string;
}

export interface DocumentText {
  id: string;
  text: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listProjects: () => request<Project[]>("/api/projects"),

  createProject: (name: string) =>
    request<Project>("/api/projects", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    }),

  listDocuments: (projectId: string) =>
    request<DocumentMeta[]>(`/api/projects/${projectId}/documents`),

  uploadDocument: (projectId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentMeta>(`/api/projects/${projectId}/documents`, {
      method: "POST",
      body: form,
    });
  },

  getDocumentText: (documentId: string) =>
    request<DocumentText>(`/api/documents/${documentId}/text`),
};
