import { useState } from 'react';
import { searchMessages } from '../services/api';

export default function SearchPanel({ onSelectResult }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [searched, setSearched] = useState(false);

  async function handleSearch(e) {
    e?.preventDefault();
    if (!query.trim()) return;
    try {
      setSearching(true);
      const data = await searchMessages(query.trim());
      setResults(data);
      setSearched(true);
    } catch (err) { console.error(err); }
    finally { setSearching(false); }
  }

  function formatTime(ts) {
    return ts ? new Date(ts * 1000).toLocaleString('zh-CN', { year: 'numeric', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';
  }

  function highlight(text, kw) {
    if (!kw || !text) return text;
    const i = text.toLowerCase().indexOf(kw.toLowerCase());
    if (i === -1) return text;
    return <>{text.slice(0, i)}<span className="bg-emerald-400/30 text-emerald-200 rounded px-0.5">{text.slice(i, i + kw.length)}</span>{text.slice(i + kw.length)}</>;
  }

  return (
    <div className="p-4">
      <form onSubmit={handleSearch} className="mb-4">
        <div className="flex gap-2">
          <input type="text" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="搜索聊天记录..."
            className="flex-1 px-3 py-2.5 rounded-xl text-sm input-glass" />
          <button type="submit" disabled={searching || !query.trim()}
            className="px-4 py-2.5 rounded-xl text-sm font-medium btn-glass disabled:opacity-40">
            {searching ? '...' : '搜索'}
          </button>
        </div>
      </form>

      {searched && (
        <div className="fade-in">
          <p className="text-[10px] text-slate-500 mb-3">找到 {results.length} 条结果</p>
          {results.length === 0 ? (
            <div className="text-center text-slate-500 py-8 text-sm">未找到匹配的消息</div>
          ) : (
            <div className="space-y-2">
              {results.map((r, i) => (
                <div key={i} onClick={() => onSelectResult(r.table?.replace('Msg_', ''))}
                  className="p-3 glass rounded-xl cursor-pointer glass-hover transition-all duration-200">
                  <div className="flex justify-between items-baseline mb-1">
                    <span className="text-[10px] text-slate-500">{formatTime(r.timestamp)}</span>
                    <span className="text-[10px] text-slate-600">{r.table}</span>
                  </div>
                  <p className="text-sm text-slate-300 line-clamp-2">{highlight(r.content, query)}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
