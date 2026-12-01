import { useState, useEffect, useRef } from 'react';
import { fetchMoments, fetchMomentUsers, fetchMomentsSummary, getExportUrl, proxyImageUrl } from '../services/api';

export default function MomentsFeed() {
  const [moments, setMoments] = useState([]);
  const [users, setUsers] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedUser, setSelectedUser] = useState(null);
  const [showUserPicker, setShowUserPicker] = useState(false);
  const [showSummary, setShowSummary] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const offsetRef = useRef(0);
  const scrollRef = useRef(null);

  useEffect(() => { loadInitial(); }, []);

  async function loadInitial() {
    try {
      setLoading(true);
      const [data, userList] = await Promise.all([
        fetchMoments(30, 0, selectedUser),
        fetchMomentUsers(),
      ]);
      setMoments(data);
      setUsers(userList);
      offsetRef.current = data.length;
      setHasMore(data.length >= 30);
    } catch (err) { console.error(err); }
    finally { setLoading(false); }
  }

  async function loadMore() {
    if (loadingMore || !hasMore) return;
    try {
      setLoadingMore(true);
      const data = await fetchMoments(30, offsetRef.current, selectedUser);
      setMoments(prev => [...prev, ...data]);
      offsetRef.current += data.length;
      setHasMore(data.length >= 30);
    } catch (err) { console.error(err); }
    finally { setLoadingMore(false); }
  }

  // Infinite scroll
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const handler = () => {
      if (el.scrollTop + el.clientHeight >= el.scrollHeight - 200) loadMore();
    };
    el.addEventListener('scroll', handler);
    return () => el.removeEventListener('scroll', handler);
  }, [hasMore, loadingMore, selectedUser]);

  // Reload when user filter changes
  useEffect(() => {
    offsetRef.current = 0;
    loadInitial();
  }, [selectedUser]);

  async function loadSummary() {
    try {
      const data = await fetchMomentsSummary(selectedUser);
      setSummary(data);
      setShowSummary(true);
    } catch (err) { console.error(err); }
  }

  function formatTime(ts) {
    if (!ts) return '';
    const d = new Date(ts * 1000);
    const now = new Date();
    const diff = (now - d) / 1000;
    if (diff < 60) return '刚刚';
    if (diff < 3600) return `${Math.floor(diff / 60)}分钟前`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}小时前`;
    if (diff < 172800) return '昨天';
    if (diff < 604800) return `${Math.floor(diff / 86400)}天前`;
    return d.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long', day: 'numeric' });
  }

  function handleExport() {
    const url = getExportUrl(selectedUser);
    window.open(url, '_blank');
  }

  const selectedUserInfo = users.find(u => u.username === selectedUser);

  return (
    <div className="flex flex-col h-full">
      {/* Top bar */}
      <div className="px-4 py-3 flex items-center gap-2 flex-shrink-0" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
        <h3 className="text-sm font-semibold text-slate-200 flex-1">🌐 朋友圈</h3>

        {/* User filter button */}
        <button onClick={() => setShowUserPicker(!showUserPicker)}
          className={`text-[10px] px-2.5 py-1.5 rounded-lg transition-all ${
            selectedUser ? 'btn-glass' : 'glass glass-hover text-slate-400'
          }`}>
          {selectedUserInfo ? `👤 ${selectedUserInfo.nick_name}` : '👤 筛选用户'}
        </button>

        {/* Summary button */}
        <button onClick={loadSummary}
          className="text-[10px] px-2.5 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">
          📊 汇总
        </button>

        {/* Export button */}
        <button onClick={handleExport}
          className="text-[10px] px-2.5 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">
          📥 导出
        </button>
      </div>

      {/* User picker dropdown */}
      {showUserPicker && (
        <div className="glass-strong mx-3 mt-2 rounded-xl p-3 max-h-60 overflow-y-auto fade-in" style={{ zIndex: 10 }}>
          <div className="flex items-center justify-between mb-2">
            <span className="text-[10px] text-slate-400">选择用户 ({users.length})</span>
            {selectedUser && (
              <button onClick={() => { setSelectedUser(null); setShowUserPicker(false); }}
                className="text-[10px] text-emerald-400 hover:text-emerald-300">清除筛选</button>
            )}
          </div>
          <div className="grid grid-cols-2 gap-1.5">
            {users.map(u => (
              <button key={u.username}
                onClick={() => { setSelectedUser(u.username); setShowUserPicker(false); }}
                className={`flex items-center gap-2 p-2 rounded-lg text-left transition-all ${
                  selectedUser === u.username ? 'session-selected' : 'hover:bg-white/5'
                }`}>
                <div className="w-7 h-7 rounded-lg flex items-center justify-center text-[10px] font-bold text-emerald-400 flex-shrink-0"
                     style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
                  {u.avatar ? <img src={u.avatar} alt="" className="w-full h-full object-cover rounded-lg" onError={e => e.target.style.display='none'} /> : (u.nick_name||'?').charAt(0)}
                </div>
                <div className="min-w-0">
                  <p className="text-xs text-slate-200 truncate">{u.nick_name}</p>
                  <p className="text-[9px] text-slate-500">{u.post_count}条</p>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Summary panel */}
      {showSummary && summary && (
        <div className="glass mx-3 mt-2 rounded-xl p-4 fade-in">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-xs font-semibold text-slate-200">📊 朋友圈汇总</h4>
            <button onClick={() => setShowSummary(false)} className="text-slate-500 hover:text-slate-300 text-xs">✕</button>
          </div>
          <div className="grid grid-cols-3 gap-3 mb-3">
            {[
              { n: summary.total_posts, l: '总动态' },
              { n: summary.total_images, l: '图片' },
              { n: summary.total_videos, l: '视频' },
              { n: summary.total_likes, l: '点赞' },
              { n: summary.total_comments, l: '评论' },
              { n: summary.unique_users, l: '参与人数' },
            ].map((s, i) => (
              <div key={i} className="text-center glass rounded-lg py-2">
                <div className="text-lg font-bold text-emerald-400">{s.n}</div>
                <div className="text-[9px] text-slate-500">{s.l}</div>
              </div>
            ))}
          </div>
          {summary.time_range?.earliest && (
            <p className="text-[9px] text-slate-500 text-center mb-2">
              {new Date(summary.time_range.earliest * 1000).toLocaleDateString('zh-CN')} ~ {new Date(summary.time_range.latest * 1000).toLocaleDateString('zh-CN')}
            </p>
          )}
          {/* Top posts */}
          {summary.top_posts?.length > 0 && (
            <div className="mt-2">
              <p className="text-[10px] text-slate-400 mb-1">🔥 热门动态</p>
              {summary.top_posts.slice(0, 5).map((p, i) => (
                <div key={i} className="text-[10px] text-slate-400 py-0.5 truncate">
                  {p.nick_name}: {p.text || '(无文字)'} · ❤️{p.likes} 💬{p.comments}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Feed */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto p-3 space-y-3">
        {loading ? (
          <div className="text-center py-12">
            <div className="inline-block w-6 h-6 border-2 border-emerald-400/30 border-t-emerald-400 rounded-full animate-spin mb-3" />
            <p className="text-slate-500 text-sm">加载朋友圈...</p>
          </div>
        ) : moments.length === 0 ? (
          <div className="text-center text-slate-500 py-12 text-sm">暂无朋友圈数据</div>
        ) : (
          <>
            {moments.map((item, i) => (
              <MomentCard key={item.tid || i} item={item} formatTime={formatTime} index={i} />
            ))}
            {loadingMore && (
              <div className="text-center py-4">
                <div className="inline-block w-4 h-4 border-2 border-emerald-400/30 border-t-emerald-400 rounded-full animate-spin" />
              </div>
            )}
            {!hasMore && moments.length > 0 && (
              <p className="text-center text-[10px] text-slate-600 py-4">— 已加载全部 —</p>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ─── 单条朋友圈卡片 ──────────────────────────────────

function MomentCard({ item, formatTime, index }) {
  const [imgErrors, setImgErrors] = useState({});

  function handleImgError(idx) {
    setImgErrors(prev => ({ ...prev, [idx]: true }));
  }

  const cols = item.images.length === 1 ? 1 : item.images.length <= 4 ? 2 : 3;

  return (
    <div className="glass rounded-2xl p-4 fade-in" style={{ animationDelay: `${Math.min(index * 0.03, 0.3)}s` }}>
      {/* Header */}
      <div className="flex items-center gap-3 mb-3">
        <div className="w-9 h-9 rounded-xl flex items-center justify-center text-emerald-400 font-semibold text-xs flex-shrink-0 overflow-hidden"
             style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
          {item.avatar ? (
            <img src={item.avatar} alt="" className="w-full h-full object-cover" onError={e => { e.target.style.display='none'; e.target.parentElement.innerHTML = (item.nick_name||'?').charAt(0); }} />
          ) : (item.nick_name || '?').charAt(0)}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-slate-200 truncate">{item.nick_name}</p>
          <p className="text-[10px] text-slate-500">{formatTime(item.create_time)}</p>
        </div>
      </div>

      {/* Text */}
      {item.text && (
        <p className="text-sm text-slate-300 leading-relaxed mb-3 whitespace-pre-wrap break-words">{item.text}</p>
      )}

      {/* Images grid */}
      {item.images.length > 0 && (
        <div className={`grid gap-1.5 mb-3 ${cols === 1 ? 'max-w-[240px]' : ''}`}
             style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
          {item.images.slice(0, 9).map((img, j) => {
            const src = proxyImageUrl(img.thumb || img.url, img.width || 0, img.height || 0, img.size || 0, img.local_id || '');
            if (imgErrors[j]) {
              return (
                <div key={j} className="aspect-square rounded-lg flex items-center justify-center"
                     style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)' }}>
                  <div className="text-center">
                    <span className="text-lg opacity-30">🖼️</span>
                    <p className="text-[8px] text-slate-600 mt-0.5">未缓存</p>
                  </div>
                </div>
              );
            }
            return (
              <div key={j} className="aspect-square rounded-lg overflow-hidden cursor-pointer hover:opacity-90 transition-opacity relative group"
                   style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)' }}
                   onClick={() => window.open(src, '_blank')}>
                <img src={src} alt=""
                     className="w-full h-full object-cover"
                     loading="lazy"
                     onError={() => handleImgError(j)} />
                {!img.local_id && (
                  <div className="absolute top-1 right-1 w-2 h-2 rounded-full bg-yellow-400/60" title="CDN加载" />
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Videos */}
      {item.videos.length > 0 && (
        <div className="mb-3 space-y-2">
          {item.videos.map((v, j) => {
            const vidSrc = v.local_id ? `/api/media/${v.local_id}` : (v.url || '');
            return (
              <div key={j} className="glass rounded-lg overflow-hidden">
                {vidSrc ? (
                  <video controls preload="metadata" className="w-full max-h-80"
                         style={{ background: '#000' }}>
                    <source src={vidSrc} type="video/mp4" />
                    您的浏览器不支持视频播放
                  </video>
                ) : (
                  <div className="p-4 text-center">
                    <span className="text-slate-400 text-xs">🎬 视频未缓存</span>
                    {v.thumb && <img src={proxyImageUrl(v.thumb)} alt="" className="w-full rounded mt-2 opacity-50" loading="lazy" onError={e => e.target.style.display='none'} />}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Location */}
      {item.location && (
        <p className="text-[10px] text-emerald-400/70 mb-2">📍 {item.location}</p>
      )}

      {/* Likes */}
      {item.likes.length > 0 && (
        <div className="flex items-start gap-1.5 mb-1.5 px-2.5 py-2 rounded-lg"
             style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.12)' }}>
          <span className="text-xs flex-shrink-0">❤️</span>
          <p className="text-[11px] text-red-300/80 leading-relaxed">
            {item.likes.map((lk, i) => (
              <span key={i}>
                {i > 0 && <span className="text-slate-600">, </span>}
                <span className="text-red-300">{lk.display_name}</span>
              </span>
            ))}
          </p>
        </div>
      )}

      {/* Comments */}
      {item.comments.length > 0 && (
        <div className="rounded-lg overflow-hidden" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)' }}>
          {item.comments.map((cm, i) => (
            <div key={i} className="px-2.5 py-1.5 text-[11px]" style={{ borderBottom: i < item.comments.length - 1 ? '1px solid rgba(255,255,255,0.04)' : 'none' }}>
              <span className="text-blue-300/80 font-medium">{cm.display_name}</span>
              <span className="text-slate-500">: </span>
              <span className="text-slate-300">{cm.content}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
