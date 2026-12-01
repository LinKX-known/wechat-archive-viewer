import { useState, useEffect, useRef } from 'react';
import { fetchMoments, fetchMomentUsers, fetchMomentsSummary, getExportUrl, proxyImageUrl, fetchMomentsMonths, fetchMomentsCount } from '../services/api';

const PAGE_SIZE = 100;   // bigger pages: reach deep history fast

export default function MomentsFeed() {
  const [moments, setMoments] = useState([]);
  const [users, setUsers] = useState([]);
  const [months, setMonths] = useState([]);
  const [activeMonth, setActiveMonth] = useState(null); // {month, start_time, end_time}
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedUser, setSelectedUser] = useState(null);
  const [showSummary, setShowSummary] = useState(false);
  const [hasMore, setHasMore] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [stage, setStage] = useState('init');
  const offsetRef = useRef(0);
  const scrollRef = useRef(null);
  const loadingRef = useRef(false);
  const hasMoreRef = useRef(true);
  const selectedUserRef = useRef(null);
  const activeMonthRef = useRef(null);

  useEffect(() => { loadingRef.current = loadingMore; }, [loadingMore]);
  useEffect(() => { hasMoreRef.current = hasMore; }, [hasMore]);
  useEffect(() => { selectedUserRef.current = selectedUser; }, [selectedUser]);
  useEffect(() => { activeMonthRef.current = activeMonth; }, [activeMonth]);

  useEffect(() => { loadInitial(); }, []);

  async function loadInitial() {
    try {
      setLoading(true);
      setStage('start');
      const user = selectedUserRef.current;
      const m = activeMonthRef.current;
      setStage('fetching');
      const [data, userList, monthList] = await Promise.all([
        fetchMoments(PAGE_SIZE, 0, user, m?.start_time, m?.end_time),
        fetchMomentUsers(),
        fetchMomentsMonths(user),
      ]);
      setStage('gotData');
      setMoments(data);
      setUsers(userList);
      setMonths(monthList);
      offsetRef.current = data.length;
      const more = data.length >= PAGE_SIZE;
      setHasMore(more);
      hasMoreRef.current = more;
      // total count for "已加载 X / 共 Y"
      try {
        setStage('counting');
        const c = await fetchMomentsCount(user, m?.start_time, m?.end_time);
        setTotal(c.total);
        setStage('counted');
      } catch (e) { setTotal(data.length); setStage('countErr:' + e.message); }
    } catch (err) {
      setStage('ERR:' + (err?.message || String(err)));
      console.error(err);
    }
    finally { setLoading(false); }
  }

  async function loadMore() {
    if (loadingRef.current || !hasMoreRef.current) return;
    loadingRef.current = true;
    setLoadingMore(true);
    try {
      const user = selectedUserRef.current;
      const m = activeMonthRef.current;
      const data = await fetchMoments(PAGE_SIZE, offsetRef.current, user, m?.start_time, m?.end_time);
      if (data.length === 0) {
        hasMoreRef.current = false;
        setHasMore(false);
      } else {
        offsetRef.current += data.length;
        setMoments(prev => {
          const existingIds = new Set(prev.map(m2 => m2.tid));
          const newItems = data.filter(m2 => !existingIds.has(m2.tid));
          return [...prev, ...newItems];
        });
        if (data.length < PAGE_SIZE) {
          hasMoreRef.current = false;
          setHasMore(false);
        }
      }
    } catch (err) { console.error(err); }
    finally {
      loadingRef.current = false;
      setLoadingMore(false);
    }
  }

  // Scroll listener - stable, uses refs
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const handler = () => {
      if (el.scrollTop + el.clientHeight >= el.scrollHeight - 300) {
        loadMore();
      }
    };
    el.addEventListener('scroll', handler, { passive: true });
    return () => el.removeEventListener('scroll', handler);
  }, []); // Empty deps - handler uses refs, never stale

  // Reload when user filter or month filter changes
  useEffect(() => {
    offsetRef.current = 0;
    hasMoreRef.current = true;
    setHasMore(true);
    setMoments([]);
    setTotal(0);   // avoid showing stale global count while loading
    loadInitial();
  }, [selectedUser, activeMonth]);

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

  const selectedUserInfo = users.find(u => {
    const uid = u.usernames ? u.usernames.join(',') : u.username;
    return uid === selectedUser;
  });

  return (
    <div className="flex h-full">
      {/* ===== 左侧：好友列表 ===== */}
      <div className="w-56 flex-shrink-0 flex flex-col" style={{ borderRight: '1px solid rgba(255,255,255,0.06)' }}>
        {/* 顶部操作栏 */}
        <div className="p-3 space-y-2" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-slate-300">🌐 朋友圈</h3>
            <span className="text-[9px] text-slate-600">
              {moments.length}/{total || moments.length}
            </span>
          </div>
          <div className="flex gap-1.5">
            <button onClick={() => { setSelectedUser(null); setActiveMonth(null); }}
              className={`flex-1 text-[10px] py-1.5 rounded-lg transition-all ${
                !selectedUser ? 'btn-glass' : 'glass glass-hover text-slate-400'
              }`}>全部</button>
            <button onClick={loadSummary}
              className="text-[10px] px-2 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">📊</button>
            <button onClick={handleExport}
              className="text-[10px] px-2 py-1.5 rounded-lg glass glass-hover text-slate-400 transition-all">📥</button>
          </div>
          {/* 月份导航 */}
          <select
            value={activeMonth?.month || ''}
            onChange={(e) => {
              const val = e.target.value;
              if (!val) { setActiveMonth(null); return; }
              const found = months.find(x => x.month === val);
              setActiveMonth(found || null);
            }}
            className="w-full text-[10px] px-2 py-1.5 rounded-lg input-glass"
          >
            <option value="">全部时间</option>
            {months.map(m => (
              <option key={m.month} value={m.month}>
                {m.month}（{m.count}条）
              </option>
            ))}
          </select>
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
          {users.map(u => {
            // Support merged users: use comma-separated wxids for filtering
            const userId = u.usernames ? u.usernames.join(',') : u.username;
            return (
            <button key={u.username}
              onClick={() => setSelectedUser(selectedUser === userId ? null : userId)}
              className={`w-full flex items-center gap-2 px-3 py-2 transition-all text-left ${
                selectedUser === userId ? 'session-selected' : 'hover:bg-white/5'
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
                <p className="text-[9px] text-slate-500">
                  {u.post_count}条动态
                  {u.missing_count > 0 && (
                    <span className="text-amber-500/70" title="这些动态已被微信从本地缓存移除，无法取回">
                      {' '}· 另有{u.missing_count}条已移出缓存
                    </span>
                  )}
                </p>
              </div>
              {selectedUser === userId && (
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 flex-shrink-0" />
              )}
            </button>
            );
          })}
        </div>
      </div>

      {/* ===== 右侧：朋友圈时间线 ===== */}
      <div ref={scrollRef} className="flex-1 overflow-y-auto">
        {/* 筛选提示 */}
        {(selectedUser || activeMonth) && (
          <div className="sticky top-0 z-10 px-4 py-2 glass-strong flex items-center justify-between" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
            <span className="text-xs text-slate-300">
              {selectedUserInfo && <>正在查看 <span className="text-emerald-400 font-medium">{selectedUserInfo.nick_name}</span></>}
              {selectedUserInfo && activeMonth && ' · '}
              {activeMonth && <span className="text-emerald-400 font-medium">{activeMonth.month}</span>}
              <span className="text-slate-500"> · 共 {total} 条</span>
              {selectedUserInfo?.missing_count > 0 && (
                <span className="text-amber-500/80 ml-2" title="微信已把这些动态从本地缓存移除">
                  （另有 {selectedUserInfo.missing_count} 条已移出本地缓存）
                </span>
              )}
            </span>
            <button onClick={() => { setSelectedUser(null); setActiveMonth(null); }}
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

// ─── 图片缩略图: 缩略图→原图→优雅占位 ────────────────

function MediaThumb({ img }) {
  // Build candidate URLs in priority order (thumb is smaller/faster)
  const candidates = []
  if (img.thumb) candidates.push(proxyImageUrl(img.thumb, img.width, img.height, img.size, '', img.token, img.key, false))
  if (img.url) candidates.push(proxyImageUrl(img.url, img.width, img.height, img.size, '', img.token, img.key, false))
  const [idx, setIdx] = useState(0)
  const [failed, setFailed] = useState(!candidates.length)
  const src = candidates[idx]

  if (failed || !src) {
    return (
      <div className="aspect-square rounded-lg flex flex-col items-center justify-center"
           style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)' }}
           title="该图片的访问令牌已过期，无法从微信服务器获取">
        <span className="text-lg opacity-25">🖼️</span>
        <p className="text-[8px] text-slate-600 mt-0.5">已过期</p>
      </div>
    )
  }

  return (
    <div className="aspect-square rounded-lg overflow-hidden cursor-pointer hover:opacity-90 transition-opacity"
         style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)' }}
         onClick={() => {
           const full = proxyImageUrl(img.url, img.width, img.height, img.size, '', img.token, img.key, false)
           window.open(full || src, '_blank')
         }}>
      <img src={src} alt="" className="w-full h-full object-cover" loading="lazy"
           onError={() => {
             if (idx + 1 < candidates.length) setIdx(idx + 1)
             else setFailed(true)
           }} />
    </div>
  )
}

// ─── 单条朋友圈卡片 ──────────────────────────────────

function MomentCard({ item, formatTime, index }) {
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

      {/* 图片 */}
      {item.images.length > 0 && (
        <div className={`grid gap-1.5 mb-3 ${
          item.images.length === 1 ? 'grid-cols-1 max-w-[280px]' :
          item.images.length <= 4 ? 'grid-cols-2' : 'grid-cols-3'
        }`}>
          {item.images.slice(0, 9).map((img, j) => (
            <MediaThumb key={j} img={img} />
          ))}
        </div>
      )}

      {/* 视频 */}
      {item.videos.length > 0 && (
        <div className="mb-3 space-y-2">
          {item.videos.map((v, j) => {
            // Large videos: use direct URL (browser handles download)
            // Small videos: proxy through API for ISAAC-64 decryption
            const isLarge = v.too_large || (v.size && v.size > 50 * 1024 * 1024);
            const vidSrc = isLarge
              ? (v.url || '')
              : proxyImageUrl(v.url, v.width, v.height, v.size, '', v.token, v.key, true);
            if (!vidSrc) return null;
            return (
              <div key={j} className="rounded-lg overflow-hidden" style={{ background: '#000', border: '1px solid rgba(255,255,255,0.08)' }}>
                <video controls preload="metadata" className="w-full max-h-80"
                       onError={e => { e.target.parentElement.innerHTML = '<div class=\'p-4 text-center text-slate-500 text-xs\'>🎬 视频无法加载</div>'; }}>
                  <source src={vidSrc} type="video/mp4" />
                </video>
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
