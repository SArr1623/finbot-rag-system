"use client";

import { ChatMessage as ChatMessageType, Source } from "@/lib/api";

interface Props {
  message: ChatMessageType;
}

export default function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"} mb-6`}>
      {!isUser && (
        <div className="w-8 h-8 rounded-lg bg-slate-900 flex items-center justify-center text-white text-xs font-bold mr-3 mt-1 shrink-0">
          FB
        </div>
      )}
      
      <div className={`max-w-[85%] ${isUser ? "order-1" : "order-2"}`}>
        {/* Message Bubble */}
        <div 
          className={`p-4 rounded-2xl shadow-sm ${
            isUser 
              ? "bg-blue-600 text-white rounded-tr-none" 
              : "bg-white border border-slate-100 rounded-tl-none"
          }`}
        >
          <p className="whitespace-pre-wrap text-sm leading-relaxed">{message.content}</p>
        </div>

        {/* Guardrail Warnings */}
        {message.output_guard?.warnings?.length > 0 && (
          <div className="mt-2 space-y-1">
            {message.output_guard.warnings.map((w: string, i: number) => (
              <div key={i} className="text-[10px] bg-amber-50 text-amber-700 px-2 py-1 rounded border border-amber-100">
                {w}
              </div>
            ))}
          </div>
        )}

        {/* Metadata: Route & Citations */}
        {!isUser && (message.route_name || message.sources?.length) && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {message.route_name && (
              <span className="text-[10px] font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-500 uppercase tracking-wider">
                Route: {message.route_name.replace("_", " ")}
              </span>
            )}
            
            {message.sources?.map((s, i) => (
              <div 
                key={i}
                className="group relative cursor-help text-[10px] font-medium px-2 py-0.5 rounded-full bg-blue-50 text-blue-600 border border-blue-100 hover:bg-blue-600 hover:text-white transition-colors"
                title={`Collection: ${s.collection} | Score: ${s.score}`}
              >
                📄 {s.document} (p.{s.page})
              </div>
            ))}
          </div>
        )}
      </div>

      {isUser && (
        <div className="w-8 h-8 rounded-lg bg-blue-100 flex items-center justify-center text-blue-700 text-xs font-bold ml-3 mt-1 shrink-0">
          U
        </div>
      )}
    </div>
  );
}
