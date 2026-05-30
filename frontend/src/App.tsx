import { useCallback, useEffect, useRef, useState } from "react";

import { api, type DocumentMeta, type Project } from "@/api";
import { DocumentViewer, type Highlight } from "@/components/DocumentViewer";
import { Button } from "@/components/ui/button";

export default function App() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState<string | null>(null);
  const [newName, setNewName] = useState("");

  const [documents, setDocuments] = useState<DocumentMeta[]>([]);
  const [doc, setDoc] = useState<DocumentMeta | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [highlight, setHighlight] = useState<Highlight | null>(null);

  const [error, setError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const refreshProjects = useCallback(async () => {
    setProjects(await api.listProjects());
  }, []);

  const refreshDocuments = useCallback(async (pid: string) => {
    setDocuments(await api.listDocuments(pid));
  }, []);

  useEffect(() => {
    refreshProjects().catch((e: Error) => setError(e.message));
  }, [refreshProjects]);

  useEffect(() => {
    setDoc(null);
    setText(null);
    setHighlight(null);
    setDocuments([]);
    if (projectId) refreshDocuments(projectId).catch((e: Error) => setError(e.message));
  }, [projectId, refreshDocuments]);

  useEffect(() => {
    setHighlight(null);
    if (!doc) {
      setText(null);
      return;
    }
    api
      .getDocumentText(doc.id)
      .then((d) => setText(d.text))
      .catch((e: Error) => setError(e.message));
  }, [doc]);

  async function createProject() {
    if (!newName.trim()) return;
    try {
      const p = await api.createProject(newName.trim());
      setNewName("");
      await refreshProjects();
      setProjectId(p.id);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function onUpload(file: File) {
    if (!projectId) return;
    try {
      const created = await api.uploadDocument(projectId, file);
      await refreshDocuments(projectId);
      setDoc(created);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center gap-3 border-b border-[--color-border] px-4 py-2.5">
        <span className="text-lg font-semibold tracking-tight">Assay</span>
        <span className="text-xs text-white/40">Postman for RAG Retrieval</span>
        <span className="ml-auto rounded bg-white/5 px-2 py-0.5 text-xs text-white/50">M0</span>
      </header>

      {error ? (
        <div className="flex items-center justify-between bg-red-500/15 px-4 py-2 text-sm text-red-200">
          <span>{error}</span>
          <button className="text-red-200/70 hover:text-red-200" onClick={() => setError(null)}>
            dismiss
          </button>
        </div>
      ) : null}

      <div className="flex min-h-0 flex-1">
        {/* Projects */}
        <nav className="flex w-60 shrink-0 flex-col border-r border-[--color-border]">
          <div className="px-3 py-2 text-xs font-semibold uppercase tracking-wide text-white/40">
            Projects
          </div>
          <div className="flex gap-1.5 px-3 pb-2">
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && createProject()}
              placeholder="New project…"
              className="min-w-0 flex-1 rounded-md border border-[--color-border] bg-transparent px-2 py-1 text-sm outline-none focus:border-[--color-accent]"
            />
            <Button onClick={createProject} aria-label="Create project">
              +
            </Button>
          </div>
          <ul className="min-h-0 flex-1 overflow-auto px-2">
            {projects.map((p) => (
              <li key={p.id}>
                <button
                  onClick={() => setProjectId(p.id)}
                  className={`mb-0.5 w-full truncate rounded px-2 py-1.5 text-left text-sm ${
                    projectId === p.id ? "bg-white/10" : "hover:bg-white/5"
                  }`}
                >
                  {p.name}
                </button>
              </li>
            ))}
            {projects.length === 0 ? (
              <li className="px-2 py-1 text-sm text-white/30">No projects yet.</li>
            ) : null}
          </ul>
        </nav>

        {/* Documents */}
        <section className="flex w-64 shrink-0 flex-col border-r border-[--color-border]">
          <div className="flex items-center justify-between px-3 py-2">
            <span className="text-xs font-semibold uppercase tracking-wide text-white/40">
              Documents
            </span>
            {projectId ? (
              <Button variant="outline" onClick={() => fileInput.current?.click()}>
                Import
              </Button>
            ) : null}
          </div>
          <input
            ref={fileInput}
            type="file"
            accept=".txt,.text,.md,.markdown"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) onUpload(f);
              e.target.value = "";
            }}
          />
          <ul className="min-h-0 flex-1 overflow-auto px-2">
            {!projectId ? (
              <li className="px-2 py-1 text-sm text-white/30">Select a project.</li>
            ) : documents.length === 0 ? (
              <li className="px-2 py-1 text-sm text-white/30">
                Import a .txt or .md to begin.
              </li>
            ) : (
              documents.map((d) => (
                <li key={d.id}>
                  <button
                    onClick={() => setDoc(d)}
                    className={`mb-0.5 w-full truncate rounded px-2 py-1.5 text-left text-sm ${
                      doc?.id === d.id ? "bg-white/10" : "hover:bg-white/5"
                    }`}
                    title={d.filename}
                  >
                    {d.filename}
                    <span className="ml-1 text-white/30">{d.num_chars}c</span>
                  </button>
                </li>
              ))
            )}
          </ul>
        </section>

        {/* Viewer */}
        <main className="min-w-0 flex-1">
          {doc && text !== null ? (
            <DocumentViewer
              filename={doc.filename}
              parser={doc.parser}
              numChars={doc.num_chars}
              text={text}
              structure={doc.structure}
              highlight={highlight}
              onSelectHeading={setHighlight}
            />
          ) : (
            <div className="flex h-full items-center justify-center text-sm text-white/30">
              {doc ? "Loading…" : "Select a document to view its text with character offsets."}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
