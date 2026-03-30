import { useEffect, useMemo, useRef, useState } from 'react';

const API_BASE = (import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
const STORAGE_KEY = 'nexusai.chat.v1';
const REQUEST_TIMEOUT_MS = 10000;

const css = `
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
:root {
  --bg: #0a0a0a;
  --surface: #111111;
  --elevated: #161616;
  --border: #1f1f1f;
  --border-hi: #2e2e2e;
  --fg: #ededed;
  --fg-2: #a1a1a1;
  --fg-3: #555555;
  --err: #ff4444;
  --ok: #3ecf8e;
  --font: 'Instrument Sans', system-ui, sans-serif;
  --mono: 'JetBrains Mono', monospace;
  --radius: 8px;
  --radius-lg: 12px;
  --transition: 140ms cubic-bezier(0.2, 0, 0, 1);
}
html, body, #root { height: 100%; background: var(--bg); }
* { scrollbar-width: thin; scrollbar-color: #2a2a2a transparent; }
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-thumb { background: #2a2a2a; border-radius: 10px; }

.app {
  font-family: var(--font);
  background: var(--bg);
  color: var(--fg);
  height: 100vh;
  display: grid;
  grid-template-rows: 44px 1fr;
  grid-template-columns: 220px 1fr;
  grid-template-areas: "header header" "side main";
  overflow: hidden;
}
.titlebar {
  grid-area: header;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  border-bottom: 1px solid var(--border);
  background: rgba(10,10,10,0.85);
}
.tb-left, .tb-logo, .tb-status, .tb-right { display: flex; align-items: center; }
.tb-left { gap: 10px; }
.tb-logo { gap: 7px; }
.tb-logo-name { font-size: 13px; font-weight: 600; }
.tb-sep { width: 1px; height: 14px; background: var(--border-hi); }
.tb-status { gap: 5px; font-size: 11px; color: var(--fg-2); }
.tb-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ok); }
.wc { width: 11px; height: 11px; border-radius: 50%; }
.wc.close { background: #ff5f57; }
.wc.min { background: #febc2e; }
.wc.max { background: #28c840; }
.tb-right { gap: 6px; }

.sidebar {
  grid-area: side;
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 8px 8px 16px;
}
.nav-section { padding: 12px 8px 6px; font-size: 10px; text-transform: uppercase; color: var(--fg-3); }
.nav-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  color: var(--fg-2);
  border: 1px solid transparent;
}
.nav-item:hover { background: var(--elevated); color: var(--fg); }
.nav-item.active { background: var(--elevated); color: var(--fg); border-color: var(--border-hi); }
.nav-icon { width: 15px; height: 15px; opacity: 0.8; }
.sidebar-bottom {
  margin-top: auto;
  padding: 8px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--surface);
}
.sb-label { font-size: 10px; color: var(--fg-3); text-transform: uppercase; margin-bottom: 6px; }
.sb-select {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border-hi);
  border-radius: 6px;
  color: var(--fg-2);
  font-size: 12px;
  font-family: var(--font);
  padding: 6px 8px;
}

.main { grid-area: main; display: flex; flex-direction: column; overflow: hidden; }
.messages { flex: 1; overflow-y: auto; padding: 20px 0; display: flex; flex-direction: column; }
.sender-row { display: flex; align-items: center; gap: 8px; padding: 0 28px; margin-bottom: 6px; margin-top: 14px; }
.sender-avatar {
  width: 20px; height: 20px; border-radius: 4px;
  display: flex; align-items: center; justify-content: center; font-size: 11px;
}
.sender-avatar.ai { background: var(--elevated); border: 1px solid var(--border-hi); }
.sender-avatar.user { background: #ededed; color: #000; }
.sender-name { font-size: 12px; color: var(--fg-2); }
.sender-time { font-size: 11px; color: var(--fg-3); }
.msg-group { padding: 0 28px; }
.bubble {
  max-width: 660px;
  padding: 4px 0;
  font-size: 13.5px;
  line-height: 1.65;
}
.bubble.ai {
  white-space: pre-wrap;
  word-break: break-word;
}
.bubble.user {
  background: var(--elevated);
  border: 1px solid var(--border-hi);
  color: var(--fg);
  border-radius: var(--radius-lg);
  margin-left: auto;
  max-width: 500px;
  padding: 11px 15px;
}

.code-block, .terminal-block {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  margin-top: 10px;
}
.cb-header, .tb-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  font-size: 11px;
  color: var(--fg-3);
  letter-spacing: 0.04em;
  font-family: var(--mono);
}
.cb-option {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  font-size: 12px;
  color: var(--fg-2);
  border-bottom: 1px solid var(--border);
  cursor: pointer;
}
.cb-option:last-child { border-bottom: none; }
.cb-option:hover { background: var(--elevated); color: var(--fg); }
.cb-num { color: var(--fg-3); width: 16px; }
.cb-cmd { font-family: var(--mono); font-size: 11.5px; line-height: 1.5; }
.cb-hint { font-size: 12px; color: var(--fg-3); padding: 8px 12px; border-top: 1px solid var(--border); }

.term-row { display: flex; gap: 8px; padding: 8px 12px; border-bottom: 1px solid var(--border); }
.term-row:last-child { border-bottom: none; }
.term-key { color: var(--fg-3); font-size: 11px; width: 70px; font-family: var(--mono); }
.term-val { color: var(--fg-2); font-size: 11px; font-family: var(--mono); white-space: pre-wrap; word-break: break-word; }
.term-section { border-top: 1px solid var(--border); padding: 8px 12px; }
.term-section h4 { font-family: var(--mono); font-size: 11px; color: var(--fg-3); margin-bottom: 6px; }
.term-section pre { color: var(--fg-2); font-family: var(--mono); font-size: 11px; white-space: pre-wrap; }

.panel {
  margin: 24px;
  border: 1px solid var(--border);
  background: var(--surface);
  border-radius: 10px;
  overflow: auto;
}
.panel h3 { font-size: 13px; color: var(--fg-2); padding: 12px; border-bottom: 1px solid var(--border); }
.panel-content { padding: 12px; }
.row-item { padding: 8px 0; border-bottom: 1px solid var(--border); color: var(--fg-2); font-size: 13px; }
.row-item:last-child { border-bottom: none; }

.input-zone { border-top: 1px solid var(--border); padding: 14px 28px 18px; }
.input-bar {
  display: flex;
  align-items: center;
  background: var(--surface);
  border: 1px solid var(--border-hi);
  border-radius: var(--radius-lg);
  overflow: hidden;
}
.input-field {
  flex: 1;
  padding: 12px 14px;
  background: transparent;
  border: none;
  outline: none;
  color: var(--fg);
  font-size: 13.5px;
  font-family: var(--font);
}
.input-actions { display: flex; align-items: center; padding-right: 6px; gap: 4px; }
.ib-btn {
  width: 30px; height: 30px; border-radius: 6px; border: none;
  background: transparent; color: var(--fg-3); cursor: pointer;
}
.ib-btn:hover { background: var(--elevated); color: var(--fg-2); }
.ib-send {
  height: 30px; padding: 0 12px; border-radius: 6px;
  border: 1px solid var(--border-hi); background: var(--elevated);
  color: var(--fg); font-size: 12px; cursor: pointer;
}
.meta-row { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
.action-btn {
  height: 26px; padding: 0 11px; border-radius: 5px;
  font-size: 11.5px; cursor: pointer; border: 1px solid;
  background: transparent;
}
.action-btn.confirm { border-color: var(--border-hi); color: var(--fg-2); }
.action-btn.cancel { border-color: var(--border); color: var(--fg-3); }
.action-btn:hover { background: var(--elevated); color: var(--fg); }
.action-btn.voice-on { border-color: #1b6f4d; color: #7de0b3; }
.action-btn.voice-off { border-color: var(--border-hi); color: var(--fg-2); }
.voice-status {
  font-size: 11px;
  padding: 4px 8px;
  border: 1px solid var(--border-hi);
  border-radius: 999px;
  color: var(--fg-2);
  background: var(--surface);
}
.voice-status.listening { color: #7de0b3; border-color: #1b6f4d; }
.voice-status.processing { color: #f7c96b; border-color: #6e5b2a; }
.voice-status.error { color: #ff9090; border-color: #6a2a2a; }
.divider { flex: 1; }
.recents-scroll { display: flex; gap: 4px; overflow-x: auto; }
.recents-label { font-size: 10px; text-transform: uppercase; color: var(--fg-3); margin-right: 4px; align-self: center; }
.recent-tag {
  height: 22px; padding: 0 8px; border-radius: 4px;
  border: 1px solid var(--border); font-size: 11px; color: var(--fg-3);
  cursor: pointer; background: transparent; font-family: var(--mono);
}
.recent-tag:hover { border-color: var(--border-hi); color: var(--fg-2); background: var(--surface); }

@media (max-width: 980px) {
  .app { grid-template-columns: 1fr; grid-template-areas: "header" "main"; }
  .sidebar { display: none; }
}
`;

function nowText() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function normalizeSavedMessages(saved) {
  if (!Array.isArray(saved)) return [];
  return saved
    .filter((m) => m && typeof m.text === 'string' && (m.role === 'user' || m.role === 'ai'))
    .map((m, i) => ({
      id: m.id || Date.now() + i,
      role: m.role,
      text: m.text,
      time: m.time || nowText(),
      structured: m.structured || null,
    }));
}

function parseResponseText(text) {
  const structured = {
    options: [],
    optionMode: null,
    terminal: null,
  };

  const isMediaChoice = /reply with 1, 2, or 3 to play in brave\./i.test(text);
  const isInstallChoice = /i found install options for/i.test(text);
  if (isMediaChoice || isInstallChoice) {
    const lines = text.split(/\r?\n/);
    for (const line of lines) {
      const numbered = line.match(/^\s*(\d+)\.\s*(.+?)\s*$/);
      if (!numbered) continue;

      const id = Number(numbered[1]);
      const body = numbered[2].trim();

      if (isInstallChoice) {
        const installParsed = body.match(/^\[(.*?)\]\s*(.*)$/);
        structured.options.push({
          id,
          source: installParsed ? installParsed[1] : '',
          cmd: installParsed ? installParsed[2] : body,
          action: `confirm install ${id}`,
        });
      } else if (isMediaChoice) {
        structured.options.push({
          id,
          source: 'youtube',
          cmd: body,
          action: String(id),
        });
      }
    }

    structured.optionMode = isMediaChoice ? 'media' : 'install';
  }

  const terminalMatch = text.match(/Terminal execution:\s*\n\$\s*(.*)\nexit_code:\s*([^\n]+)([\s\S]*)$/i);
  if (terminalMatch) {
    const command = terminalMatch[1].trim();
    const exitCode = terminalMatch[2].trim();
    const rest = terminalMatch[3] || '';

    const stdoutMatch = rest.match(/stdout:\s*\n([\s\S]*?)(?:\nstderr:\s*\n|$)/i);
    const stderrMatch = rest.match(/stderr:\s*\n([\s\S]*)$/i);
    structured.terminal = {
      command,
      exitCode,
      stdout: stdoutMatch ? stdoutMatch[1].trim() : '',
      stderr: stderrMatch ? stderrMatch[1].trim() : '',
    };
  }

  if (!structured.options.length && !structured.terminal) return null;
  return structured;
}

function App() {
  const [messages, setMessages] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
      return normalizeSavedMessages(saved);
    } catch {
      return [];
    }
  });
  const [input, setInput] = useState('');
  const [activeNav, setActiveNav] = useState('chat');
  const [personality, setPersonality] = useState('friendly');
  const [personalities, setPersonalities] = useState(['friendly', 'sarcastic', 'robotic']);
  const [backendStatus, setBackendStatus] = useState('Checking');
  const [availableCommands, setAvailableCommands] = useState([]);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [voiceState, setVoiceState] = useState('idle');
  const [voiceTranscript, setVoiceTranscript] = useState('');
  const [voiceError, setVoiceError] = useState('');
  const bottomRef = useRef(null);
  const voicePollRef = useRef(null);
  const lastSubmittedTranscriptRef = useRef('');

  function clearVoicePolling() {
    if (voicePollRef.current) {
      clearInterval(voicePollRef.current);
      voicePollRef.current = null;
    }
  }

  async function apiFetch(path, options = {}, timeoutMs = REQUEST_TIMEOUT_MS) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(`${API_BASE}${path}`, { ...options, signal: controller.signal });
      let payload = null;
      try {
        payload = await res.json();
      } catch {
        payload = null;
      }

      if (!res.ok) {
        const detail = payload?.detail || payload?.error || `HTTP ${res.status}`;
        throw new Error(String(detail));
      }

      return payload;
    } catch (error) {
      if (error?.name === 'AbortError') {
        throw new Error('Request timed out. Check backend connectivity.');
      }
      throw error;
    } finally {
      clearTimeout(timer);
    }
  }

  useEffect(() => {
    // Keep a deeper local history so multi-turn clarification flows survive refresh.
    localStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-500)));
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => () => clearVoicePolling(), []);

  async function refreshBackendState() {
    try {
      await apiFetch('/api/status');
      setBackendStatus('Ready');
    } catch {
      setBackendStatus('Offline');
    }

    try {
      const cmdData = await apiFetch('/api/commands');
      setAvailableCommands(cmdData.command_examples || []);
    } catch {
      setAvailableCommands([]);
    }

    try {
      const perData = await apiFetch('/api/personalities');
      const keys = Object.keys(perData || {});
      if (keys.length > 0) {
        setPersonalities(keys);
        if (!keys.includes(personality)) {
          setPersonality(keys[0]);
        }
      }
    } catch {
      // Ignore personality fetch errors.
    }
  }

  useEffect(() => {
    let mounted = true;

    async function bootstrap() {
      await refreshBackendState();
    }

    bootstrap();
    const timer = setInterval(bootstrap, 12000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, [personality]);

  async function stopVoiceMode(manual = false) {
    clearVoicePolling();
    try {
      await apiFetch('/api/speech/stop', { method: 'POST' }, 8000);
    } catch {
      // Ignore stop errors; we still reset UI state.
    }

    setVoiceEnabled(false);
    if (manual) {
      setVoiceState('idle');
      setVoiceTranscript('');
      setVoiceError('');
      lastSubmittedTranscriptRef.current = '';
    }
  }

  async function setVoiceFailure(message) {
    setVoiceState('error');
    setVoiceError(message);
    await stopVoiceMode(false);
  }

  function startVoicePolling() {
    clearVoicePolling();
    voicePollRef.current = setInterval(async () => {
      try {
        const status = await apiFetch('/api/speech/status', {}, 8000);
        const transcript = String(status?.transcript || '').trim();

        if (transcript) {
          setVoiceTranscript(transcript);
        }

        if (status?.error) {
          await setVoiceFailure(`Voice error: ${status.error}`);
          return;
        }

        if (status?.isListening) {
          setVoiceState('listening');
          return;
        }

        if (status?.isFinal) {
          setVoiceState('processing');
          clearVoicePolling();

          if (transcript) {
            const marker = transcript.toLowerCase();
            if (lastSubmittedTranscriptRef.current !== marker) {
              lastSubmittedTranscriptRef.current = marker;
              await send(transcript);
            }
          }

          await stopVoiceMode(false);
          setVoiceState('idle');
          return;
        }

        setVoiceState('processing');
      } catch (error) {
        await setVoiceFailure(`Voice polling failed: ${String(error.message || error)}`);
      }
    }, 800);
  }

  async function startVoiceMode() {
    setVoiceError('');
    setVoiceTranscript('');
    lastSubmittedTranscriptRef.current = '';
    try {
      await apiFetch('/api/speech/start', { method: 'POST' }, 8000);
      setVoiceEnabled(true);
      setVoiceState('listening');
      startVoicePolling();
    } catch (error) {
      await setVoiceFailure(`Voice start failed: ${String(error.message || error)}`);
    }
  }

  async function toggleVoiceMode() {
    if (voiceEnabled) {
      await stopVoiceMode(true);
      return;
    }
    await startVoiceMode();
  }

  const recentCommands = useMemo(() => {
    const users = messages.filter((m) => m.role === 'user').map((m) => m.text.trim()).filter(Boolean);
    const deduped = [];
    for (let i = users.length - 1; i >= 0; i -= 1) {
      if (!deduped.includes(users[i])) deduped.push(users[i]);
      if (deduped.length >= 8) break;
    }
    return deduped;
  }, [messages]);

  async function send(rawText) {
    const text = (rawText || input).trim();
    if (!text) return;

    if (['/clear', 'clear chat', 'clear history'].includes(text.toLowerCase())) {
      clearHistory();
      return;
    }

    const userMsg = {
      id: Date.now(),
      role: 'user',
      text,
      time: nowText(),
      structured: null,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');

    try {
      const data = await apiFetch('/api/command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command: text, personality }),
      });
      setBackendStatus('Ready');
      const responseText = data.response || 'No response';
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: 'ai',
          text: responseText,
          time: nowText(),
          structured: parseResponseText(responseText),
        },
      ]);
    } catch (error) {
      setBackendStatus('Offline');
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 2,
          role: 'ai',
          text: `Backend error: ${String(error.message || error)}\nTip: ensure API server is running on ${API_BASE}.`,
          time: nowText(),
          structured: null,
        },
      ]);
    }
  }

  function clearHistory() {
    setMessages([]);
    localStorage.removeItem(STORAGE_KEY);
  }

  function renderChat() {
    let lastRole = null;
    return (
      <>
        <div className="messages">
          {messages.map((msg) => {
            const showSender = msg.role !== lastRole;
            lastRole = msg.role;
            return (
              <div key={msg.id}>
                {showSender && (
                  <div className="sender-row">
                    <div className={`sender-avatar ${msg.role}`}>{msg.role === 'ai' ? 'N' : 'U'}</div>
                    <span className="sender-name">{msg.role === 'ai' ? 'Nexus' : 'You'}</span>
                    <span className="sender-time">{msg.time}</span>
                  </div>
                )}
                <div className="msg-group">
                  <div className={`bubble ${msg.role}`}>{msg.text}
                    {msg.structured?.options?.length > 0 && (
                      <div className="code-block">
                        <div className="cb-header">
                          {msg.structured.optionMode === 'media' ? 'PLAY OPTIONS' : 'INSTALL OPTIONS'}
                        </div>
                        {msg.structured.options.map((o) => (
                          <div key={o.id} className="cb-option" onClick={() => send(o.action || `confirm install ${o.id}`)}>
                            <span className="cb-num">{o.id}.</span>
                            <span className="cb-cmd">{o.cmd}</span>
                          </div>
                        ))}
                        <div className="cb-hint">
                          {msg.structured.optionMode === 'media'
                            ? 'Type 1, 2, or 3, or click a result above.'
                            : 'Type confirm install number or click an option above.'}
                        </div>
                      </div>
                    )}
                    {msg.structured?.terminal && (
                      <div className="terminal-block">
                        <div className="tb-header">TERMINAL</div>
                        <div className="term-row">
                          <span className="term-key">cmd</span>
                          <span className="term-val">$ {msg.structured.terminal.command}</span>
                        </div>
                        <div className="term-row">
                          <span className="term-key">exit</span>
                          <span className="term-val">{msg.structured.terminal.exitCode}</span>
                        </div>
                        {msg.structured.terminal.stdout && (
                          <div className="term-section">
                            <h4>stdout</h4>
                            <pre>{msg.structured.terminal.stdout}</pre>
                          </div>
                        )}
                        {msg.structured.terminal.stderr && (
                          <div className="term-section">
                            <h4>stderr</h4>
                            <pre>{msg.structured.terminal.stderr}</pre>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
          <div ref={bottomRef} />
        </div>

        <div className="input-zone">
          <div className="input-bar">
            <input
              className="input-field"
              placeholder="Message Nexus or type a command..."
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && send()}
            />
            <div className="input-actions">
              <button className="ib-btn" onClick={toggleVoiceMode} title="Voice mode toggle">
                {voiceEnabled ? 'Mic On' : 'Mic'}
              </button>
              <button className="ib-send" onClick={() => send()}>Send</button>
            </div>
          </div>
          <div className="meta-row">
            <span className={`voice-status ${voiceState}`}>
              Voice: {voiceState === 'idle' ? 'idle' : voiceState}
            </span>
            {voiceTranscript && <span className="voice-status">Heard: {voiceTranscript}</span>}
            {voiceError && <span className="voice-status error">{voiceError}</span>}
            <button className="action-btn confirm" onClick={() => send('confirm')}>Confirm</button>
            <button className="action-btn cancel" onClick={() => send('cancel')}>Cancel</button>
            <button
              className={`action-btn ${voiceEnabled ? 'voice-on' : 'voice-off'}`}
              onClick={toggleVoiceMode}
            >
              {voiceEnabled ? 'Disable Voice' : 'Enable Voice'}
            </button>
            <button className="action-btn confirm" onClick={() => send('confirm install 1 as admin')}>Install As Admin</button>
            <button className="action-btn cancel" onClick={clearHistory}>Clear Chat</button>
            <div className="divider" />
            <div className="recents-scroll">
              <span className="recents-label">Recent</span>
              {recentCommands.map((cmd, i) => (
                <button key={`${cmd}-${i}`} className="recent-tag" onClick={() => send(cmd)}>{cmd}</button>
              ))}
            </div>
          </div>
        </div>
      </>
    );
  }

  function renderCommands() {
    return (
      <div className="panel">
        <h3>Command Palette</h3>
        <div className="panel-content">
          {(availableCommands.length ? availableCommands : ['help', 'install vscode', 'confirm', 'cancel']).map((cmd) => (
            <div key={cmd} className="row-item" onClick={() => { setActiveNav('chat'); setInput(cmd); }} role="button" tabIndex={0}>
              {cmd}
            </div>
          ))}
        </div>
      </div>
    );
  }

  function renderHistory() {
    const history = messages.filter((m) => m.role === 'user');
    return (
      <div className="panel">
        <h3>Chat History</h3>
        <div className="panel-content">
          {history.length === 0 && <div className="row-item">No history yet.</div>}
          {history.map((m) => <div key={m.id} className="row-item">[{m.time}] {m.text}</div>)}
        </div>
      </div>
    );
  }

  function renderTerminal() {
    const terminalMsgs = messages.filter((m) => m.structured?.terminal);
    return (
      <div className="panel">
        <h3>Terminal View</h3>
        <div className="panel-content">
          {terminalMsgs.length === 0 && <div className="row-item">No terminal output yet.</div>}
          {terminalMsgs.map((m) => (
            <div key={m.id} className="terminal-block" style={{ marginBottom: 10 }}>
              <div className="tb-header">{m.time}</div>
              <div className="term-row"><span className="term-key">cmd</span><span className="term-val">$ {m.structured.terminal.command}</span></div>
              <div className="term-row"><span className="term-key">exit</span><span className="term-val">{m.structured.terminal.exitCode}</span></div>
              {m.structured.terminal.stdout && <div className="term-section"><h4>stdout</h4><pre>{m.structured.terminal.stdout}</pre></div>}
              {m.structured.terminal.stderr && <div className="term-section"><h4>stderr</h4><pre>{m.structured.terminal.stderr}</pre></div>}
            </div>
          ))}
        </div>
      </div>
    );
  }

  function renderSettings() {
    return (
      <div className="panel">
        <h3>Settings</h3>
        <div className="panel-content">
          <div className="row-item">Backend: {backendStatus}</div>
          <div className="row-item">Personality: {personality}</div>
          <div className="row-item">Voice mode: {voiceEnabled ? 'enabled' : 'disabled'} ({voiceState})</div>
          {voiceTranscript && <div className="row-item">Latest transcript: {voiceTranscript}</div>}
          {voiceError && <div className="row-item">Voice error: {voiceError}</div>}
          <div className="row-item">
            <button className={`action-btn ${voiceEnabled ? 'voice-on' : 'voice-off'}`} onClick={toggleVoiceMode}>
              {voiceEnabled ? 'Disable voice mode' : 'Enable voice mode'}
            </button>
            <button className="action-btn confirm" onClick={refreshBackendState}>Retry backend check</button>
          </div>
          <div className="row-item">
            <button className="action-btn cancel" onClick={clearHistory}>Clear chat history</button>
          </div>
        </div>
      </div>
    );
  }

  function renderHelp() {
    return (
      <div className="panel">
        <h3>Help</h3>
        <div className="panel-content">
          <div className="row-item">Use install command then option number then confirm.</div>
          <div className="row-item">Use confirm install 1 as admin when package requires elevation.</div>
          <div className="row-item">Terminal view shows command, exit code, stdout and stderr.</div>
        </div>
      </div>
    );
  }

  const nav = [
    { id: 'chat', label: 'Chat', icon: 'C' },
    { id: 'commands', label: 'Commands', icon: '>' },
    { id: 'history', label: 'History', icon: 'H' },
    { id: 'terminal', label: 'Terminal', icon: 'T' },
    { id: 'settings', label: 'Settings', icon: 'S' },
    { id: 'help', label: 'Help', icon: '?' },
  ];

  return (
    <>
      <style>{css}</style>
      <div className="app">
        <header className="titlebar">
          <div className="tb-left">
            <div className="tb-logo">
              <span className="tb-logo-name">Nexus AI</span>
            </div>
            <div className="tb-sep" />
            <div className="tb-status"><div className="tb-dot" />{backendStatus}</div>
          </div>
          <div className="tb-right"><div className="wc close" /><div className="wc min" /><div className="wc max" /></div>
        </header>

        <nav className="sidebar">
          <div className="nav-section">Assistant</div>
          {nav.map((item) => (
            <div key={item.id} className={`nav-item ${activeNav === item.id ? 'active' : ''}`} onClick={() => setActiveNav(item.id)}>
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </div>
          ))}
          <div className="sidebar-bottom">
            <div className="sb-label">Mode</div>
            <select className="sb-select" value={personality} onChange={(e) => setPersonality(e.target.value)}>
              {personalities.map((mode) => (
                <option key={mode} value={mode}>{mode}</option>
              ))}
            </select>
          </div>
        </nav>

        <main className="main">
          {activeNav === 'chat' && renderChat()}
          {activeNav === 'commands' && renderCommands()}
          {activeNav === 'history' && renderHistory()}
          {activeNav === 'terminal' && renderTerminal()}
          {activeNav === 'settings' && renderSettings()}
          {activeNav === 'help' && renderHelp()}
        </main>
      </div>
    </>
  );
}

export default App;
