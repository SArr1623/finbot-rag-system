"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { FinBotAPI, User } from "@/lib/api";

export default function AdminPage() {
  const [user, setUser] = useState<User | null>(null);
  const [documents, setDocuments] = useState<any[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [stats, setStats] = useState<any>(null);
  const router = useRouter();

  useEffect(() => {
    const u = FinBotAPI.getCurrentUser();
    if (!u || u.role !== "c_level") {
      router.push("/chat");
      return;
    }
    setUser(u);
    loadData();
  }, [router]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [docsResp, usersResp] = await Promise.all([
        FinBotAPI.getDocuments(),
        FinBotAPI.getUsers(),
      ]);
      setDocuments(docsResp.documents || []);
      setUsers(usersResp.users || []);
      
      const health = await fetch("http://localhost:8000/health").then(r => r.json());
      setStats(health.qdrant);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>, collection: string) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploading(true);
    try {
      await FinBotAPI.uploadDocument(file, collection);
      alert(`Successfully uploaded and indexed ${file.name}`);
      loadData();
    } catch (err: any) {
      alert(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDoc = async (filename: string) => {
    if (!confirm(`Are you sure you want to delete ${filename}?`)) return;
    try {
      await FinBotAPI.deleteDocument(filename);
      loadData();
    } catch (err: any) {
      alert(`Delete failed: ${err.message}`);
    }
  };

  const handleIngestAll = async () => {
    if (!confirm("This will re-index all documents in the data folder. Proceed?")) return;
    setLoading(true);
    try {
      await FinBotAPI.triggerIngest();
      alert("Full re-ingestion complete!");
      loadData();
    } catch (err: any) {
      alert(`Ingestion failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  if (!user) return null;

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col">
      <header className="bg-white border-b border-slate-200 px-8 py-4 flex items-center justify-between shadow-sm">
        <div className="flex items-center space-x-4">
          <div className="bg-slate-900 text-white w-10 h-10 rounded-xl flex items-center justify-center font-bold text-xl">FB</div>
          <h1 className="text-xl font-bold text-slate-800">Admin Control Center</h1>
        </div>
        <button onClick={() => router.push("/chat")} className="text-sm font-semibold text-blue-600 hover:text-blue-700">Back to Chat</button>
      </header>

      <main className="p-8 max-w-7xl mx-auto w-full space-y-8">
        {/* System Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
            <div className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-1">Total Indexed Chunks</div>
            <div className="text-3xl font-bold text-slate-900">{stats?.points_count || 0}</div>
          </div>
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
            <div className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-1">Active Documents</div>
            <div className="text-3xl font-bold text-slate-900">{documents.length}</div>
          </div>
          <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-100">
            <div className="text-xs font-bold text-slate-400 uppercase tracking-widest mb-1">Vector DB Status</div>
            <div className="text-3xl font-bold text-green-600 uppercase tracking-tighter">Healthy</div>
          </div>
        </div>

        {/* Action Bar */}
        <div className="flex justify-between items-center">
            <h2 className="text-2xl font-bold text-slate-900">Knowledge Base Management</h2>
            <button 
                onClick={handleIngestAll}
                disabled={loading}
                className="bg-slate-900 text-white px-6 py-2 rounded-xl text-sm font-bold hover:bg-slate-800 transition-colors shadow-lg shadow-slate-200"
            >
                {loading ? "Processing..." : "Trigger Full Re-Ingestion"}
            </button>
        </div>

        {/* Document Collections */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          {["general", "finance", "engineering", "marketing"].map(col => (
            <div key={col} className="bg-white rounded-2xl shadow-sm border border-slate-100 flex flex-col overflow-hidden">
              <div className="p-6 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
                <h3 className="font-bold text-slate-800 uppercase tracking-wider text-sm">{col} Collection</h3>
                <label className="cursor-pointer bg-blue-600 text-white px-3 py-1.5 rounded-lg text-xs font-bold hover:bg-blue-700 transition-colors shadow-md shadow-blue-100">
                  + Upload
                  <input type="file" className="hidden" onChange={(e) => handleUpload(e, col)} disabled={uploading} />
                </label>
              </div>
              <div className="flex-1 overflow-y-auto max-h-64 p-4">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="text-slate-400 font-bold border-b border-slate-50">
                      <th className="pb-2">Filename</th>
                      <th className="pb-2">Size</th>
                      <th className="pb-2 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {documents.filter(d => d.collection.includes(col)).map(doc => (
                      <tr key={doc.filename} className="group">
                        <td className="py-3 font-medium text-slate-700">{doc.filename}</td>
                        <td className="py-3 text-slate-400">{doc.size_kb} KB</td>
                        <td className="py-3 text-right">
                          <button onClick={() => handleDeleteDoc(doc.filename)} className="text-slate-300 hover:text-red-500 font-bold transition-colors">Delete</button>
                        </td>
                      </tr>
                    ))}
                    {documents.filter(d => d.collection.includes(col)).length === 0 && (
                      <tr><td colSpan={3} className="py-8 text-center text-slate-400 italic">No documents in this collection</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>

        {/* Users Management */}
        <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            <div className="p-6 border-b border-slate-100 bg-slate-50/50 flex items-center justify-between">
                <h3 className="font-bold text-slate-800 uppercase tracking-wider text-sm">User Accounts & RBAC Roles</h3>
            </div>
            <div className="p-6">
                 <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="text-slate-400 font-bold border-b border-slate-50">
                      <th className="pb-4">Name</th>
                      <th className="pb-4">Username</th>
                      <th className="pb-4">Role</th>
                      <th className="pb-4">Department</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-50">
                    {users.map(u => (
                      <tr key={u.username} className="hover:bg-slate-50/50 transition-colors">
                        <td className="py-4 font-bold text-slate-900">{u.name}</td>
                        <td className="py-4 text-slate-600">{u.username}</td>
                        <td className="py-4">
                            <span className={`px-2 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                                u.role === 'c_level' ? 'bg-red-100 text-red-700' :
                                u.role === 'finance' ? 'bg-green-100 text-green-700' :
                                u.role === 'engineering' ? 'bg-purple-100 text-purple-700' :
                                u.role === 'marketing' ? 'bg-orange-100 text-orange-700' : 'bg-blue-100 text-blue-700'
                            }`}>
                                {u.role}
                            </span>
                        </td>
                        <td className="py-4 text-slate-500">{u.department}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
            </div>
        </div>
      </main>
    </div>
  );
}
