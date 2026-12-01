import { useState, useEffect } from 'react';
import { fetchMoments } from '../services/api';

export default function MomentsFeed() {
  const [moments, setMoments] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => { loadMoments(); }, []);

  async function loadMoments() {
    try {
      setLoading(true);
      const data = await fetchMoments(50);
      setMoments(data);
    } catch (err) { console.error(err); }
    finally { setLoading(false); }
  }

  function formatTime(ts) {
    if (!ts) return '';
    const d = new Date(ts * 1000);
    const now = new Date();
    const diff = (now - d) / 1000;
    if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}小时前`;
    if (diff < 172800) return '昨天';
    return d.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' });
  }

  // Parse XML content to extract text and media
  function parseContent(xml) {
    if (!xml) return { text: '', images: [], location: null };
    const textMatch = xml.match(/<contentDesc><!\[CDATA\[([\s\S]*?)\]\]><\/contentDesc>/) ||
                      xml.match(/<contentDesc>([\s\S]*?)<\/contentDesc>/);
    const text = textMatch ? textMatch[1].trim() : '';

    const images = [];
    const urlRegex = /<url><!\[CDATA\[([\s\S]*?)\]\]><\/url>/g;
    let m;
    while ((m = urlRegex.exec(xml)) !== null && images.length < 9) {
      if (m[1] && m[1].startsWith('http')) images.push(m[1]);
    }

    const locMatch = xml.match(/<location poiName="([^"]*)"/);
    const location = locMatch ? locMatch[1] : null;

    return { text, images, location };
  }

  if (loading) {
    return (
      <div className="p-8 text-center">
        <div className="inline-block w-6 h-6 border-2 border-emerald-400/30 border-t-emerald-400 rounded-full animate-spin mb-3" />
        <p className="text-slate-500 text-sm">加载朋友圈...</p>
      </div>
    );
  }

  return (
    <div className="p-4 space-y-3 overflow-y-auto h-full">
      <div className="flex items-center justify-between mb-2">
        <h3 className="text-sm font-semibold text-slate-200">🌐 朋友圈</h3>
        <span className="text-[10px] text-slate-500 glass rounded-full px-2 py-0.5">{moments.length} 条动态</span>
      </div>

      {moments.length === 0 ? (
        <div className="text-center text-slate-500 py-12 text-sm">暂无朋友圈数据</div>
      ) : (
        moments.map((item, i) => {
          const parsed = parseContent(item.content);
          return (
            <div key={item.tid || i} className="glass rounded-2xl p-4 fade-in" style={{ animationDelay: `${i * 0.05}s` }}>
              {/* Header */}
              <div className="flex items-center gap-3 mb-3">
                <div className="w-9 h-9 rounded-xl flex items-center justify-center text-emerald-400 font-semibold text-xs"
                     style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
                  {(item.nick_name || item.user_name || '?').charAt(0)}
                </div>
                <div className="flex-1">
                  <p className="text-sm font-medium text-slate-200">{item.nick_name || item.user_name}</p>
                  <p className="text-[10px] text-slate-500">{formatTime(item.create_time)}</p>
                </div>
              </div>

              {/* Text */}
              {parsed.text && (
                <p className="text-sm text-slate-300 leading-relaxed mb-3 whitespace-pre-wrap">{parsed.text}</p>
              )}

              {/* Images grid */}
              {parsed.images.length > 0 && (
                <div className={`grid gap-1.5 mb-3 ${
                  parsed.images.length === 1 ? 'grid-cols-1 max-w-[240px]' :
                  parsed.images.length <= 4 ? 'grid-cols-2' : 'grid-cols-3'
                }`}>
                  {parsed.images.map((url, j) => (
                    <div key={j} className="aspect-square rounded-lg overflow-hidden" style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)' }}>
                      <img src={url} alt="" className="w-full h-full object-cover opacity-80 hover:opacity-100 transition-opacity"
                           onError={(e) => { e.target.style.display = 'none'; }} />
                    </div>
                  ))}
                </div>
              )}

              {/* Location */}
              {parsed.location && (
                <p className="text-[10px] text-emerald-400/70">📍 {parsed.location}</p>
              )}
            </div>
          );
        })
      )}
    </div>
  );
}
