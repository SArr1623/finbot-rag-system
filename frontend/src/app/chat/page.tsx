"use client";

import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { FinBotAPI, ChatMessage as ChatMessageType, User } from "@/lib/api";
import ChatMessage from "@/components/ChatMessage";

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessageType[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [user, setUser] = useState<User | null>(null);
  const router = useRouter();
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const u = FinBotAPI.getCurrentUser();
    if (!u) {
      router.push("/login");
    } else {
      setUser(u);
      setMessages([{
        role: "assistant",
        content: `Hello ${u.name}! I'm FinBot. I have access to ${u.allowed_collections.join(", ")} documents for you. How can I help today?`
      }]);
    }
  }, [router]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg: ChatMessageType = { role: "user", content: input };
    setMessages(prev => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const resp = await FinBotAPI.chat(input);
      const assistantMsg: ChatMessageType = {
        role: "assistant",
        content: resp.answer,
        route_name: resp.route_name,
        sources: resp.sources,
        rbac_blocked: resp.rbac_blocked,
        rbac_message: resp.rbac_message,
        input_guard: resp.input_guard,
        output_guard: resp.output_guard,
      };
      setMessages(prev => [...prev, assistantMsg]);
    } catch (err: any) {
      setMessages(prev => [...prev, { 
        role: "assistant", 
        content: `Error: ${err.message}. Please try again.` 
      }]);
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    FinBotAPI.logout();
    router.push("/login");
  };

  if (!user) return null;

  return (
    <div className="flex flex-col h-screen bg-slate-50">
      {/* Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-3 flex items-center justify-between shadow-sm z-10">
        <div className="flex items-center space-x-4">
          <div className="bg-slate-900 text-white w-10 h-10 rounded-xl flex items-center justify-center font-bold text-xl shadow-md">FB</div>
          <div>
            <h1 className="text-lg font-bold text-slate-800 leading-none">FinBot</h1>
            <div className="flex items-center mt-1">
              <span className="w-2 h-2 rounded-full bg-green-500 mr-2 animate-pulse"></span>
              <span className="text-xs text-slate-500 font-medium">RBAC Secure Pipeline Active</span>
            </div>
          </div>
        </div>
        
        <div className="flex items-center space-x-6">
          <div className="text-right hidden sm:block">
            <div className="text-sm font-semibold text-slate-900">{user.name}</div>
            <div className="text-[10px] text-slate-500 uppercase tracking-wider font-bold">
              {user.role} • {user.department}
            </div>
          </div>
          <button 
            onClick={handleLogout}
            className="text-slate-400 hover:text-red-500 transition-colors p-2 rounded-lg hover:bg-red-50"
            title="Logout"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
            </svg>
          </button>
        </div>
      </header>

      {/* Main Chat Area */}
      <main className="flex-1 overflow-y-auto p-6 md:px-24 lg:px-48 scrollbar-thin scrollbar-thumb-slate-200">
        <div className="space-y-4">
          {messages.map((m, i) => (
            <ChatMessage key={i} message={m} />
          ))}
          {loading && (
            <div className="flex justify-start mb-6 animate-fade-in">
              <div className="w-8 h-8 rounded-lg bg-slate-900 flex items-center justify-center text-white text-xs font-bold mr-3 mt-1 shrink-0">FB</div>
              <div className="bg-white border border-slate-100 p-4 rounded-2xl rounded-tl-none shadow-sm flex space-x-1.5">
                <div className="w-2 h-2 bg-slate-300 rounded-full animate-bounce delay-75"></div>
                <div className="w-2 h-2 bg-slate-300 rounded-full animate-bounce delay-150"></div>
                <div className="w-2 h-2 bg-slate-300 rounded-full animate-bounce delay-300"></div>
              </div>
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>
      </main>

      {/* Input Area */}
      <footer className="bg-white border-t border-slate-200 p-6 md:px-24 lg:px-48">
        {/* Recommended Questions */}
        {!loading && messages.length <= 2 && (
          <div className="max-w-4xl mx-auto mb-6 flex flex-wrap gap-2 justify-center">
            {[
              "What are the core HR leave policies?",
              "Show me the engineering tech stack requirements.",
              "What was the marketing spend for Q4?",
              "Summary of financial performance.",
              "Overview of FinBot architecture."
            ].map((q, i) => (
              <button
                key={i}
                onClick={() => { setInput(q); }}
                className="text-[11px] font-semibold px-3 py-1.5 rounded-full bg-slate-50 text-slate-500 border border-slate-200 hover:bg-blue-50 hover:text-blue-600 hover:border-blue-200 transition-all cursor-pointer"
              >
                {q}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSend} className="max-w-4xl mx-auto flex items-end space-x-4">
          <div className="flex-1 relative">
            <textarea
              className="w-full border border-slate-200 rounded-2xl px-5 py-4 pr-12 text-sm focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none transition-all resize-none max-h-40 min-h-[56px] bg-slate-50/50"
              placeholder="Ask a question about financial reports, HR policies, or engineering specs..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  handleSend(e as any);
                }
              }}
              rows={1}
            />
            <div className="absolute right-4 bottom-4 text-[10px] text-slate-400 font-medium">
              Press Enter ↵
            </div>
          </div>
          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="w-14 h-14 bg-blue-600 text-white rounded-2xl shadow-lg shadow-blue-200 flex items-center justify-center hover:bg-blue-700 transition-all disabled:bg-slate-200 disabled:shadow-none shrink-0"
          >
            <svg className={`w-6 h-6 ${loading ? 'opacity-0' : 'opacity-100'}`} fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
            </svg>
            {loading && (
              <svg className="w-6 h-6 absolute animate-spin" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            )}
          </button>
        </form>
        <div className="mt-4 flex items-center justify-center space-x-8">
           <div className="flex items-center text-[10px] text-slate-400 uppercase tracking-widest font-bold">
             <span className="w-1.5 h-1.5 rounded-full bg-blue-500 mr-2"></span>
             Docling Parser
           </div>
           <div className="flex items-center text-[10px] text-slate-400 uppercase tracking-widest font-bold">
             <span className="w-1.5 h-1.5 rounded-full bg-purple-500 mr-2"></span>
             Semantic Router
           </div>
           <div className="flex items-center text-[10px] text-slate-400 uppercase tracking-widest font-bold">
             <span className="w-1.5 h-1.5 rounded-full bg-orange-500 mr-2"></span>
             PII/Injection Guard
           </div>
        </div>
      </footer>
    </div>
  );
}
