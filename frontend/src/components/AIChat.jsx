import { useState, useRef, useEffect } from 'react';
import { chat } from '../services/api';

export default function AIChat({ contextUsername }) {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState([
    { role: 'assistant', content: '你好！我是你的微信聊天记录助手 🤖\n\n你可以问我：\n• "上周我和谁聊得最多？"\n• "帮我找关于租房的聊天记录"\n• "总结一下我和XX最近的对话"' },
  ]);
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  async function handleSend(e) {
    e?.preventDefault();
    if (!input.trim() || loading) return;
    const userMsg = input.trim();
    setInput('');
    setMessages((p) => [...p, { role: 'user', content: userMsg }]);
    setLoading(true);
    try {
      const history = messages.slice(-10).map((m) => ({ role: m.role, content: m.content }));
      const result = await chat(userMsg, contextUsername, history);
      setMessages((p) => [...p, { role: 'assistant', content: result.reply, sources: result.sources }]);
    } catch (err) {
      setMessages((p) => [...p, { role: 'assistant', content: `❌ ${err.message}` }]);
    } finally { setLoading(false); }
  }

  return (
    <div className="flex flex-col h-full">
      <div className="px-4 py-3" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)', background: 'linear-gradient(135deg, rgba(16,185,129,0.05), rgba(99,102,241,0.05))' }}>
        <h3 className="font-semibold text-slate-200 text-sm">🤖 AI 聊天助手</h3>
        {contextUsername && <p className="text-[10px] text-slate-500 mt-0.5">上下文: {contextUsername}</p>}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} fade-in`}>
            <div className={`max-w-[90%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
              msg.role === 'user' ? 'bubble-self rounded-tr-sm text-emerald-100' : 'bubble-other rounded-tl-sm text-slate-200'
            }`}>
              <p className="whitespace-pre-wrap">{msg.content}</p>
              {msg.sources?.length > 0 && (
                <div className="mt-2 pt-2" style={{ borderTop: '1px solid rgba(255,255,255,0.08)' }}>
                  <p className="text-[10px] text-slate-500 mb-1">📎 参考记录:</p>
                  {msg.sources.slice(0, 3).map((s, j) => (
                    <p key={j} className="text-[10px] text-slate-500 truncate">• {s.content.substring(0, 60)}...</p>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bubble-other px-4 py-3 rounded-2xl rounded-tl-sm">
              <div className="flex space-x-1.5">
                {[0, 1, 2].map((i) => <span key={i} className="w-1.5 h-1.5 bg-slate-400 rounded-full pulse-dot" style={{ animationDelay: `${i * 0.2}s` }} />)}
              </div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form onSubmit={handleSend} className="p-3" style={{ borderTop: '1px solid rgba(255,255,255,0.06)' }}>
        <div className="flex gap-2">
          <input type="text" value={input} onChange={(e) => setInput(e.target.value)}
            placeholder="问我关于聊天记录的问题..." disabled={loading}
            className="flex-1 px-3 py-2.5 rounded-xl text-sm input-glass" />
          <button type="submit" disabled={loading || !input.trim()}
            className="px-4 py-2.5 rounded-xl text-sm font-medium btn-glass">发送</button>
        </div>
      </form>
    </div>
  );
}
