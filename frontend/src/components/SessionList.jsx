export default function SessionList({ sessions, selectedUser, onSelect, loading }) {
  if (loading) {
    return (
      <div className="p-8 text-center">
        <div className="inline-block w-6 h-6 border-2 border-emerald-400/30 border-t-emerald-400 rounded-full animate-spin mb-3" />
        <p className="text-slate-500 text-sm">加载中...</p>
      </div>
    );
  }

  if (!sessions.length) {
    return <div className="p-8 text-center text-slate-500 text-sm">暂无会话记录</div>;
  }

  function formatTime(ts) {
    if (!ts) return '';
    const d = new Date(ts * 1000);
    const now = new Date();
    if (d.toDateString() === now.toDateString()) {
      return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    }
    const yesterday = new Date(now);
    yesterday.setDate(yesterday.getDate() - 1);
    if (d.toDateString() === yesterday.toDateString()) return '昨天';
    return d.toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' });
  }

  function getDisplayName(s) {
    return s.remark || s.nick_name || s.username;
  }

  return (
    <div className="py-1">
      {sessions.map((s) => (
        <div
          key={s.username}
          onClick={() => onSelect(s.username)}
          className={`flex items-center px-4 py-3 cursor-pointer transition-all duration-200 mx-2 my-0.5 rounded-xl ${
            selectedUser === s.username
              ? 'session-selected'
              : 'hover:bg-white/5'
          }`}
        >
          {/* Avatar */}
          <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 overflow-hidden"
               style={{ background: 'linear-gradient(135deg, rgba(16,185,129,0.2), rgba(99,102,241,0.2))', border: '1px solid rgba(255,255,255,0.1)' }}>
            {s.avatar_url ? (
              <img src={s.avatar_url} alt="" className="w-full h-full object-cover"
                   onError={(e) => { e.target.style.display = 'none'; e.target.nextSibling.style.display = 'flex'; }} />
            ) : null}
            <span className="text-emerald-400 font-semibold text-sm" style={{ display: s.avatar_url ? 'none' : 'flex' }}>
              {getDisplayName(s).charAt(0)}
            </span>
          </div>

          {/* Content */}
          <div className="ml-3 flex-1 min-w-0">
            <div className="flex justify-between items-baseline">
              <span className="font-medium text-slate-200 truncate text-sm">
                {getDisplayName(s)}
              </span>
              <span className="text-[10px] text-slate-500 flex-shrink-0 ml-2">
                {formatTime(s.last_timestamp)}
              </span>
            </div>
            <p className="text-xs text-slate-500 truncate mt-0.5">
              {s.summary || '(无消息)'}
            </p>
          </div>

          {/* Unread badge */}
          {s.unread_count > 0 && (
            <span className="ml-2 bg-emerald-500/80 text-white text-[10px] rounded-full min-w-[18px] h-[18px] flex items-center justify-center flex-shrink-0 px-1"
                  style={{ boxShadow: '0 0 8px rgba(16,185,129,0.4)' }}>
              {s.unread_count > 99 ? '99+' : s.unread_count}
            </span>
          )}
        </div>
      ))}
    </div>
  );
}
