import { useState, useEffect, useRef } from 'react';
import { fetchMoments, fetchMomentUsers, fetchMomentsSummary, getExportUrl, proxyImageUrl } from '../services/api';

export default function MomentsFeed() {
  const [moments, setMoments] = useState([]);
  const [users, setUsers] = useState([]);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedUser, setSelectedUser] = useState(null);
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

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const handler = () => {
      if (el.scrollTop + el.clientHeight >= el.scrollHeight - 200) loadMore();
    };
    el.addEventListener('scroll', handler);
    return () => el.removeEventListener('scroll', handler);
  }, [hasMore, loadingMore, selectedUser]);

  useEffect(() => { offsetRef.current = 0; loadInitial(); }, [selectedUser]);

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
    window.open(getExportUrl(selectedUser), '_blank');
  }

  const selectedUserInfo = users.find(u => u.username === selectedUser);

  return (
    <div className="flex h-full">
      {/* ===== 左侧：好友列表 ===== */}
      <div className="w-56 flex-shrink-0 flex flex-col" style={{ borderRight: '1px solid rgba(255,255,255,0.06)' }}>
        {/* 顶部操作栏 */}
        <div className="p-3 space-y-2" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-slate-300">🌐 朋友圈</h3>
            <span className="text-[9px] text-slate-600">{moments.length}条</span>
          </div>
          <div className="flex gap-1.5">
            <button onClick={() => { setSelectedUser(null); }}
              className={`flex-1 text-[10px] py-1.5 rounded-lg transition-all ${
                !selectedUser ? 'btn-glass' : 'glass glass-hover text-slate-400'
              }`}>全部</button>
            <button onClick={loadSummary}
              className="text-[10px] px-2 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">📊</button>
            <button onClick={handleExport}
              className="text-[10px] px-2 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">📥</button>
          </div>
        </div>

        {/* 汇总面板 */}
        {showSummary && summary && (
          <div className="mx-2 mt-2 glass rounded-xl p-3 fade-in">
            <div className="flex items-center justify-between mb-2">
              <span className="text-[10px] font-semibold text-slate-200">📊 汇总</span>
              <button onClick={() => setShowSummary(false)} className="text-slate-500 hover:text-slate-300 text-[10px]">✕</button>
            </div>
            <div className="grid grid-cols-3 gap-2 mb-2">
              {[
                { n: summary.total_posts, l: '动态' },
                { n: summary.total_images, l: '图片' },
                { n: summary.total_videos, l: '视频' },
                { n: summary.total_likes, l: '点赞' },
                { n: summary.total_comments, l: '评论' },
                { n: summary.unique_users, l: '人数' },
              ].map((s, i) => (
                <div key={i} className="text-center glass rounded-lg py-1.5">
                  <div className="text-sm font-bold text-emerald-400">{s.n}</div>
                  <div className="text-[8px] text-slate-500">{s.l}</div>
                </div>
              ))}
            </div>
            {summary.time_range?.earliest && (
              <p className="text-[8px] text-slate-500 text-center">
                {new Date(summary.time_range.earliest * 1000).toLocaleDateString('zh-CN')} ~ {new Date(summary.time_range.latest * 1000).toLocaleDateString('zh-CN')}
              </p>
            )}
          </div>
        )}

        {/* 好友列表 */}
        <div className="flex-1 overflow-y-auto py-1">
          <div className="px-3 py-1.5">
            <span className="text-[9px] text-slate-500 uppercase tracking-wider">好友 ({users.length})</span>
          </div>
          {users.map(u => (
            <button key={u.username}
              onClick={() => setSelectedUser(selectedUser === u.username ? null : u.username)}
              className={`w-full flex items-center gap-2 px-3 py-2 transition-all text-left ${
                selectedUser === u.username ? 'session-selected' : 'hover:bg-white/5'
              }`}>
              <div className="w-8 h-8 rounded-lg flex items-center justify-center text-[10px] font-bold text-emerald-400 flex-shrink-0 overflow-hidden"
                   style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
                {u.avatar ? (
                  <img src={u.avatar} alt="" className="w-full h-full object-cover" onError={e => { e.target.style.display='none'; e.target.nextSibling.style.display='flex'; }} />
                ) : null}
                <span style={{ display: u.avatar ? 'none' : 'flex' }}>{(u.nick_name||'?').charAt(0)}</span>
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-slate-200 truncate">{u.nick_name}</p>
                <p className="text-[9px] text-slate-500">{u.post_count}条动态</p>
              </div>
              {selectedUser === u.username && (
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0" />
              )}
            </button>
          ))}
        </div>
      </div>

      {/* ===== 右侧：朋友圈时间线 ===== */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        {/* 筛选提示 */}
        {selectedUser && selectedUserInfo && (
          <div className="sticky top-0 z-10 px-4 py-2 glass-strong flex items-center justify-between" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
            <span className="text-xs text-slate-300">
              正在查看 <span className="text-emerald-400 font-medium">{selectedUserInfo.nick_name}</span> 的朋友圈
            </span>
            <button onClick={() => setSelectedUser(null)}
              className="text-[10px] text-slate-400 hover:text-emerald-400 transition-colors">✕ 清除筛选</button>
          </div>
        )}

        {/* 时间线 */}
        <div className="p-4 space-y-3 max-w-2xl mx-auto">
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
    </div>
  );
}

// ─── 单条朋友圈卡片 ──────────────────────────────────

function MomentCard({ item, formatTime, index }) {
  // 只显示有 local_id 的图片（精确匹配的），其余不显示避免错配
  const validImages = item.images.filter(img => img.local_id);
  const hasUncachedImages = item.images.length > validImages.length;

  return (
    <div className="glass rounded-2xl p-4 fade-in" style={{ animationDelay: `${Math.min(index * 0.03, 0.3)}s` }}>
      {/* Header */}
      <div className="flex items-center gap-3 mb-3">
        <div className="w-10 h-10 rounded-xl flex items-center justify-center text-emerald-400 font-semibold text-sm flex-shrink-0 overflow-hidden"
             style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
          {item.avatar ? (
            <img src={item.avatar} alt="" className="w-full h-full object-cover" onError={e => { e.target.style.display='none'; e.target.parentElement.innerHTML = (item.nick_name||'?').charAt(0); }} />
          ) : (item.nick_name || '?').charAt(0)}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-slate-200">{item.nick_name}</p>
          <p className="text-[10px] text-slate-500">{formatTime(item.create_time)}</p>
        </div>
      </div>

      {/* Text */}
      {item.text && (
        <p className="text-sm text-slate-300 leading-relaxed mb-3 whitespace-pre-wrap break-words">{item.text}</p>
      )}

      {/* Images - 只显示精确匹配的 */}
      {validImages.length > 0 && (
        <div className={`grid gap-1.5 mb-3 ${
          validImages.length === 1 ? 'grid-cols-1 max-w-[280px]' :
          validImages.length <= 4 ? 'grid-cols-2' : 'grid-cols-3'
        }`}>
          {validImages.map((img, j) => (
            <div key={j} className="aspect-square rounded-lg overflow-hidden cursor-pointer hover:opacity-90 transition-opacity"
                 style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)' }}
                 onClick={() => window.open(`/api/media/${img.local_id}`, '_blank')}>
              <img src={`/api/media/${img.local_id}`} alt=""
                   className="w-full h-full object-cover" loading="lazy"
                   onError={e => { e.target.style.display='none'; }} />
            </div>
          ))}
        </div>
      )}

      {/* 未缓存图片提示 */}
      {hasUncachedImages && (
        <p className="text-[10px] text-slate-600 mb-2 italic">
          📷 {item.images.length - validImages.length} 张图片未在本地缓存
        </p>
      )}

      {/* Videos - 只显示有 local_id 的 */}
      {item.videos.filter(v => v.local_id).length > 0 && (
        <div className="mb-3 space-y-2">
          {item.videos.filter(v => v.local_id).map((v, j) => (
            <div key={j} className="rounded-lg overflow-hidden" style={{ background: '#000', border: '1px solid rgba(255,255,255,0.08)' }}>
              <video controls preload="metadata" className="w-full max-h-80">
                <source src={`/api/media/${v.local_id}`} type="video/mp4" />
              </video>
            </div>
          ))}
        </div>
      )}

      {/* 未缓存视频提示 */}
      {item.videos.length > item.videos.filter(v => v.local_id).length && (
        <p className="text-[10px] text-slate-600 mb-2 italic">
          🎬 {item.videos.length - item.videos.filter(v => v.local_id).length} 个视频未在本地缓存
        </p>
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
