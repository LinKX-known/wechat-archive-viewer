import { useState, useEffect } from 'react';
import SessionList from './components/SessionList';
import ChatWindow from './components/ChatWindow';
import SearchPanel from './components/SearchPanel';
import AIChat from './components/AIChat';
import MomentsFeed from './components/MomentsFeed';
import { fetchSessions } from './services/api';

const TABS = [
  { id: 'chat', label: '💬', name: '聊天' },
  { id: 'moments', label: '🌐', name: '朋友圈' },
  { id: 'search', label: '🔍', name: '搜索' },
  { id: 'ai', label: '🤖', name: 'AI' },
];

export default function App() {
  const [sessions, setSessions] = useState([]);
  const [selectedUser, setSelectedUser] = useState(null);
  const [activeTab, setActiveTab] = useState('chat');
  const [loading, setLoading] = useState(true);

  useEffect(() => { loadSessions(); }, []);

  async function loadSessions() {
    try {
      setLoading(true);
      const data = await fetchSessions(200);
      setSessions(data);
    } catch (err) {
      console.error('Failed to load sessions:', err);
    } finally {
      setLoading(false);
    }
  }

  // 朋友圈模式：全屏双栏布局（MomentsFeed 自带左侧好友列表）
  if (activeTab === 'moments') {
    return (
      <div className="relative flex flex-col h-screen overflow-hidden" style={{ zIndex: 1 }}>
        {/* 顶部导航栏 - 始终可见 */}
        <div className="flex px-4 py-2 gap-2 glass-strong flex-shrink-0" style={{ borderBottom: '1px solid rgba(255,255,255,0.08)' }}>
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-1.5 rounded-xl text-xs font-medium transition-all duration-300 ${
                activeTab === tab.id
                  ? 'tab-active text-emerald-400'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-white/5'
              }`}
            >
              <span>{tab.label}</span>
              <span className="ml-1.5">{tab.name}</span>
            </button>
          ))}
          <div className="flex-1" />
          <span className="text-[10px] text-slate-600 self-center">WeChat Archive Viewer</span>
        </div>
        {/* 朋友圈全屏内容 */}
        <div className="flex-1 min-h-0">
          <MomentsFeed />
        </div>
      </div>
    );
  }

  // 其他模式：左侧面板 + 右侧内容
  return (
    <div className="relative flex h-screen overflow-hidden" style={{ zIndex: 1 }}>
      {/* Left sidebar */}
      <div className="w-80 flex-shrink-0 flex flex-col glass-strong" style={{ borderRight: '1px solid rgba(255,255,255,0.08)' }}>
        {/* Top nav tabs */}
        <div className="flex px-2 pt-3 pb-1 gap-1">
          {TABS.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex-1 py-2 rounded-xl text-xs font-medium transition-all duration-300 ${
                activeTab === tab.id
                  ? 'tab-active text-emerald-400'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-white/5'
              }`}
            >
              <span className="text-base">{tab.label}</span>
              <span className="block mt-0.5">{tab.name}</span>
            </button>
          ))}
        </div>

        {/* Content area */}
        <div className="flex-1 overflow-y-auto mt-1">
          {activeTab === 'search' ? (
            <SearchPanel onSelectResult={(u) => { setSelectedUser(u); setActiveTab('chat'); }} />
          ) : activeTab === 'ai' ? (
            <AIChat contextUsername={selectedUser} />
          ) : (
            <SessionList
              sessions={sessions}
              selectedUser={selectedUser}
              onSelect={setSelectedUser}
              loading={loading}
            />
          )}
        </div>

        {/* Bottom status */}
        <div className="px-4 py-2 text-center text-[10px] text-slate-500 border-t border-white/5">
          {sessions.length} 个会话 · WeChat Archive Viewer
        </div>
      </div>

      {/* Right main area */}
      <div className="flex-1 flex flex-col min-w-0">
        {activeTab === 'ai' ? (
          <div className="flex-1 flex items-center justify-center">
            <div className="text-center fade-in">
              <div className="text-5xl mb-4 opacity-30">🤖</div>
              <p className="text-slate-500 text-sm">← 请在左侧面板使用 AI 对话</p>
            </div>
          </div>
        ) : selectedUser ? (
          <ChatWindow username={selectedUser} displayName={sessions.find(s => s.username === selectedUser)?.remark || sessions.find(s => s.username === selectedUser)?.nick_name || selectedUser} />
        ) : (
          <div className="flex-1 flex flex-col items-center justify-center fade-in">
            <div className="glass rounded-3xl p-12 text-center max-w-md">
              <div className="text-6xl mb-6 opacity-40">💬</div>
              <h2 className="text-xl font-light text-slate-300 mb-2">选择一个聊天开始查看</h2>
              <p className="text-sm text-slate-500">共 {sessions.length} 个会话</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
