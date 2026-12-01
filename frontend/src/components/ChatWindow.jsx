import { useState, useEffect, useRef } from 'react';
import { fetchMessages } from '../services/api';

const MSG_TYPE = { TEXT: 1, IMAGE: 3, VOICE: 34, VIDEO: 43, EMOJI: 47, LINK: 49, SYSTEM: 10000 };

export default function ChatWindow({ username, displayName }) {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(true);
  const bottomRef = useRef(null);

  useEffect(() => { loadMessages(); }, [username]);

  async function loadMessages() {
    try {
      setLoading(true);
      const data = await fetchMessages(username, 100);
      setMessages(data);
      setTimeout(() => bottomRef.current?.scrollIntoView({ behavior: 'smooth' }), 100);
    } catch (err) {
      console.error('Failed to load messages:', err);
    } finally {
      setLoading(false);
    }
  }

  function formatTime(ts) {
    if (!ts) return '';
    return new Date(ts * 1000).toLocaleString('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' });
  }

  function renderContent(msg) {
    const t = msg.msg_type;
    if (t === MSG_TYPE.TEXT) {
      let text = msg.content || '';
      if (text.includes(':\n')) text = text.split(':\n').slice(1).join(':\n');
      return <p className="whitespace-pre-wrap break-words">{text}</p>;
    }
    const icons = { [MSG_TYPE.IMAGE]: '🖼️ 图片', [MSG_TYPE.VOICE]: '🎤 语音', [MSG_TYPE.VIDEO]: '🎬 视频', [MSG_TYPE.EMOJI]: '😊 表情', [MSG_TYPE.LINK]: '🔗 链接/文件' };
    if (icons[t]) return <span className="opacity-60 italic">{icons[t]}</span>;
    if (t === MSG_TYPE.SYSTEM) return <span className="text-slate-500 text-xs">{msg.content}</span>;
    return <span className="opacity-50 text-xs">[类型 {t}] {(msg.content || '').substring(0, 80)}</span>;
  }

  function groupByDate(msgs) {
    const groups = [];
    let cur = '';
    for (const m of msgs) {
      const d = new Date(m.timestamp * 1000).toLocaleDateString('zh-CN');
      if (d !== cur) { cur = d; groups.push({ date: d, messages: [] }); }
      groups[groups.length - 1].messages.push(m);
    }
    return groups;
  }

  const groups = groupByDate(messages);

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-6 py-4 glass" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-200">{displayName || username}</h2>
          <span className="text-[10px] text-slate-500 glass rounded-full px-3 py-1">{messages.length} 条消息</span>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-1">
        {loading ? (
          <div className="text-center py-12">
            <div className="inline-block w-6 h-6 border-2 border-emerald-400/30 border-t-emerald-400 rounded-full animate-spin mb-3" />
            <p className="text-slate-500 text-sm">加载中...</p>
          </div>
        ) : messages.length === 0 ? (
          <div className="text-center text-slate-500 py-12 text-sm">暂无消息记录</div>
        ) : (
          groups.map((group, gi) => (
            <div key={gi} className="fade-in">
              <div className="flex justify-center my-4">
                <span className="glass rounded-full px-3 py-1 text-[10px] text-slate-400">{group.date}</span>
              </div>
              {group.messages.map((msg) => (
                <div key={msg.local_id} className={`flex mb-2 ${msg.is_self ? 'justify-end' : 'justify-start'}`}>
                  <div className="max-w-[70%]">
                    {!msg.is_self && msg.sender_nick && (
                      <p className="text-[10px] text-slate-500 mb-1 ml-1">{msg.sender_nick}</p>
                    )}
                    <div className={`px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
                      msg.is_self ? 'bubble-self rounded-tr-sm text-emerald-100' : 'bubble-other rounded-tl-sm text-slate-200'
                    }`}>
                      {renderContent(msg)}
                    </div>
                    <p className={`text-[10px] text-slate-600 mt-1 ${msg.is_self ? 'text-right mr-1' : 'ml-1'}`}>
                      {formatTime(msg.timestamp)}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
