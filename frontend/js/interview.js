(() => {
  'use strict';
  const CFG = window.CG_CONFIG || {
    apiUrl: p => p,
    loginUrl: next => '/frontend/Login.html?next=' + encodeURIComponent(next || '/frontend/Ai-interview.html'),
  };

  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));

  const INTERVIEW_PAGE = '/frontend/Ai-interview.html';
  const TYPE_LABELS = {
    adaptive: 'Mixed (Adaptive)',
    technical: 'Technical',
    hr: 'HR',
    behavioral: 'Behavioral',
  };

  function redirectToLogin() {
    window.location.href = CFG.loginUrl(INTERVIEW_PAGE);
  }

  async function requestJson(path, { method = 'GET', body, isFormData = false } = {}) {
    const headers = {};
    if (!isFormData) headers['Content-Type'] = 'application/json';
    let res;
    try {
      res = await fetch(CFG.apiUrl(path), {
        method,
        headers,
        credentials: 'include',
        body: isFormData ? body : (body ? JSON.stringify(body) : undefined),
      });
    } catch {
      throw Object.assign(
        new Error('Cannot reach the CareerGenie AI server. Check that start_careergenie.bat is running.'),
        { retryable: true }
      );
    }
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && path.startsWith('/api/interview')) {
      throw Object.assign(new Error(data.error || 'Please log in to use AI Interview.'), { status: 401 });
    }
    if (!res.ok) {
      throw Object.assign(
        new Error(data.error || data.message || `Request failed (HTTP ${res.status})`),
        { status: res.status, retryable: !!data.retryable }
      );
    }
    return data;
  }

  const api = (path, opts) => requestJson('/api/interview' + path, opts);

  const speech = new SpeechService({ lang: 'en-US' });
  const S = {
    sid: null, qIndex: 1, min: 5, max: 15, role: '', level: 'junior',
    interviewType: 'adaptive', useResume: true, hasResume: false, resumeUsed: false,
    phase: 'idle', micOn: true, ended: false, question: null, pending: null,
    t0: 0, timer: null, dims: null,
  };

  /* ---------- auth & config bootstrap ---------- */
  async function verifyAuth() {
    try {
      const data = await requestJson('/api/auth/status');
      const label = data.full_name || data.username || String(data.user_id || 'Guest');
      const isGuest = !data.authenticated;
      $('userChip').textContent = isGuest ? 'G' : String(label).trim()[0].toUpperCase();
      $('userChip').title = isGuest ? 'Guest mode' : `Signed in as ${data.full_name || ''} (@${data.username || data.user_id})`;
      const logoutBtn = $('logoutBtn');
      if (logoutBtn) logoutBtn.hidden = isGuest;
      return true;
    } catch {
      $('setupError').hidden = false;
      $('setupError').textContent = 'Could not reach the CareerGenie AI server. Make sure start_careergenie.bat is running.';
      return false;
    }
  }

  async function checkInterviewHealth() {
    try {
      const h = await api('/health');
      if (!h.gemini_configured) {
        $('aiConfigNote').hidden = false;
        $('aiConfigNote').innerHTML = '<strong>AI not configured:</strong> <code>GEMINI_API_KEY</code> is missing in <code>.env</code>. Add your key and restart the server to generate live AI questions and evaluations.';
      } else {
        $('aiConfigNote').hidden = true;
      }
    } catch { }
  }

  /* ---------- phases / status ---------- */
  const PHASE_TEXT = {
    idle: 'Your turn: tap the microphone or type your answer',
    speaking: 'Genie is speaking...',
    listening: 'Listening to your answer...',
    processing: 'Evaluating your answer with AI...',
  };

  function setPhase(p) {
    S.phase = p;
    $('avatarBox').dataset.phase = p;
    $('qcard').classList.toggle('listening', p === 'listening');
    const ms = $('micStatus');
    ms.textContent = PHASE_TEXT[p] || '';
    ms.classList.toggle('live', p === 'listening');
    $('evalSpinner').hidden = p !== 'processing';
    $('micBig').disabled = p === 'processing';
    $('sendText').disabled = p === 'processing';
  }

  /* ---------- waveform ---------- */
  const cv = $('wave');
  const g = cv.getContext('2d');
  function resizeCanvas() {
    if (!cv.clientWidth) return;
    cv.width = cv.clientWidth * devicePixelRatio;
    cv.height = 74 * devicePixelRatio;
  }
  addEventListener('resize', resizeCanvas);
  (function draw(t) {
    requestAnimationFrame(draw);
    if (!cv.clientWidth) return;
    if (cv.width !== cv.clientWidth * devicePixelRatio) resizeCanvas();
    const W = cv.width, H = cv.height, n = 90, bw = W / n;
    g.clearRect(0, 0, W, H);
    const lv = S.phase === 'listening' ? speech.levels(n) : null;
    for (let i = 0; i < n; i++) {
      let a = 0.04;
      if (S.phase === 'speaking') a = 0.12 + 0.35 * Math.abs(Math.sin(t / 180 + i * .45) * Math.sin(t / 530 + i * .13));
      else if (S.phase === 'listening') a = lv ? Math.min(1, lv[i] * 1.6) + 0.04 : 0.1 + 0.15 * Math.abs(Math.sin(t / 250 + i * .3));
      else if (S.phase === 'processing') a = 0.08 + 0.1 * Math.abs(Math.sin(t / 300 - i * .2));
      const h = Math.max(2 * devicePixelRatio, a * H);
      g.fillStyle = S.phase === 'listening' ? '#34d399' : '#3b82f6';
      g.globalAlpha = 0.5 + a * .5;
      g.fillRect(i * bw + bw * .25, (H - h) / 2, bw * .5, h);
    }
    g.globalAlpha = 1;
  })(0);

  /* ---------- setup ---------- */
  const DEFAULT_ROLES = [
    'Data Analyst', 'Python Developer', 'Java Developer',
    'Web Developer', 'Full Stack Developer', 'AI/ML Engineer',
  ];

  function renderRoleChips(roles) {
    $('roleChips').innerHTML = roles.map(r => `<button type="button" class="chip" data-v="${esc(r)}">${esc(r)}</button>`).join('');
  }

  function selectRole(roleName) {
    S.role = roleName;
    let matched = false;
    document.querySelectorAll('#roleChips .chip').forEach(c => {
      const hit = c.dataset.v.toLowerCase() === roleName.toLowerCase();
      c.classList.toggle('active', hit);
      if (hit) matched = true;
    });
    $('customRole').value = matched ? '' : roleName;
  }

  async function loadRolesConfig() {
    renderRoleChips(DEFAULT_ROLES);
    try {
      const data = await api('/roles');
      if (Array.isArray(data.roles) && data.roles.length) {
        renderRoleChips(data.roles);
      }
      if (Array.isArray(data.interview_types) && data.interview_types.length) {
        $('typeChips').innerHTML = data.interview_types.map(t =>
          `<button type="button" class="chip${t.id === S.interviewType ? ' active' : ''}" data-v="${esc(t.id)}">${esc(t.label)}</button>`
        ).join('');
      }
    } catch { }
  }

  function buildSetup() {
    $('roleChips').onclick = e => {
      const b = e.target.closest('.chip');
      if (!b) return;
      document.querySelectorAll('#roleChips .chip').forEach(c => c.classList.toggle('active', c === b));
      $('customRole').value = '';
      S.role = b.dataset.v;
    };
    $('customRole').oninput = e => {
      document.querySelectorAll('#roleChips .chip').forEach(c => c.classList.remove('active'));
      S.role = e.target.value.trim();
    };
    $('typeChips').onclick = e => {
      const b = e.target.closest('.chip');
      if (!b) return;
      document.querySelectorAll('#typeChips .chip').forEach(c => c.classList.toggle('active', c === b));
      S.interviewType = b.dataset.v;
    };
    $('levelChips').onclick = e => {
      const b = e.target.closest('.chip');
      if (!b) return;
      document.querySelectorAll('#levelChips .chip').forEach(c => c.classList.toggle('active', c === b));
      S.level = b.dataset.v;
    };
    $('useResume').onchange = e => { S.useResume = e.target.checked; };
    $('quickUploadBtn').onclick = () => $('quickResumeFile').click();
    $('quickResumeFile').onchange = handleQuickResumeUpload;

    const savedName = localStorage.getItem('userName') || localStorage.getItem('name') || '';
    if (savedName) $('candName').value = savedName;

    const notes = [];
    if (!speech.recognitionSupported) {
      notes.push('Speech recognition is not supported in this browser, so you can type your answers below. Chrome or Edge is recommended for voice mode.');
    }
    if (!speech.synthesisSupported) {
      notes.push('Spoken audio is not supported here; questions will be shown as text.');
    }
    if (notes.length) {
      $('supportNote').hidden = false;
      $('supportNote').textContent = notes.join(' ');
    }
  }

  /* ---------- resume context ---------- */
  function renderResumeSummary(rec) {
    if (!rec) {
      S.hasResume = false;
      $('resumeTitle').textContent = 'No resume saved yet';
      $('resumeMeta').textContent = 'Upload a PDF or DOCX resume here (or in Resume Analysis) to get resume-based questions.';
      $('useResumeWrap').hidden = true;
      $('resumeRoleHint').hidden = true;
      return;
    }
    S.hasResume = true;
    S.useResume = $('useResume').checked;
    const skillCount = (rec.skills || []).length;
    const projCount = rec.projects_count || 0;
    const atsText = rec.ats_score != null ? ` · ATS ${rec.ats_score}%` : '';
    $('resumeTitle').textContent = rec.original_filename || 'Saved resume ready';
    $('resumeMeta').textContent = `${skillCount} skills · ${projCount} projects detected${atsText}`;
    $('useResumeWrap').hidden = false;

    if (rec.candidate_name && !$('candName').value.trim()) {
      $('candName').value = rec.candidate_name;
    }
    const roles = (rec.recommended_roles || []).slice(0, 3);
    if (roles.length) {
      $('resumeRoleHint').hidden = false;
      $('resumeRoleHint').innerHTML = '<span>Suggested from your resume:</span>' +
        roles.map(r => `<button type="button" data-role="${esc(r)}">${esc(r)}</button>`).join('');
      $('resumeRoleHint').onclick = e => {
        const b = e.target.closest('button[data-role]');
        if (b) selectRole(b.dataset.role);
      };
    } else {
      $('resumeRoleHint').hidden = true;
    }
  }

  async function loadSavedResume() {
    try {
      const data = await requestJson('/api/resume/latest');
      renderResumeSummary(data.resume);
    } catch {
      $('resumeTitle').textContent = 'Resume context optional';
      $('resumeMeta').textContent = 'Could not check saved resume right now.';
    }
  }

  async function handleQuickResumeUpload() {
    const file = $('quickResumeFile').files[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('resume', file);
    $('quickUploadBtn').disabled = true;
    $('resumeTitle').textContent = 'Analyzing resume...';
    $('resumeMeta').textContent = file.name;
    try {
      const res = await requestJson('/api/upload-resume', { method: 'POST', body: fd, isFormData: true });
      if (res.candidate?.name && !$('candName').value.trim()) {
        $('candName').value = res.candidate.name;
      }
      await loadSavedResume();
    } catch (e) {
      $('setupError').hidden = false;
      $('setupError').textContent = 'Resume upload failed: ' + e.message;
      await loadSavedResume();
    } finally {
      $('quickUploadBtn').disabled = false;
      $('quickResumeFile').value = '';
    }
  }

  function show(which) {
    ['setup', 'stage', 'report'].forEach(k => { $(k).hidden = k !== which; });
    $('liveCol').hidden = which !== 'stage' && which !== 'report';
    $('pastCol').hidden = which === 'stage';
    $('endBtn').hidden = which !== 'stage';
  }

  function setError(msg, retry) {
    $('errBox').hidden = !msg;
    $('errText').textContent = msg || '';
    $('retryBtn').hidden = !retry;
  }

  function resetTimer() {
    if (S.timer) { clearInterval(S.timer); S.timer = null; }
    $('timer').textContent = '00:00';
  }

  function startTimer() {
    if (S.timer) return;
    S.t0 = Date.now();
    S.timer = setInterval(() => {
      const s = Math.floor((Date.now() - S.t0) / 1000);
      $('timer').textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
    }, 1000);
  }

  /* ---------- start / resume ---------- */
  async function startInterview() {
    $('setupError').hidden = true;
    if (!S.role || S.role.length < 2) {
      $('setupError').hidden = false;
      $('setupError').textContent = 'Please choose or type a job role.';
      return;
    }
    $('startBtn').disabled = true;
    $('startSpinner').hidden = false;
    $('startBtnLabel').textContent = 'Preparing your interviewer...';
    try {
      const name = $('candName').value.trim();
      if (name) { try { localStorage.setItem('userName', name); } catch { } }
      const r = await api('/start', {
        method: 'POST',
        body: {
          role: S.role,
          level: S.level,
          interview_type: S.interviewType,
          use_resume: S.hasResume && $('useResume').checked,
          candidate_name: name,
        },
      });
      resetTimer();
      beginSession(r, true, r.greeting);
    } catch (e) {
      if (e.status !== 401) {
        $('setupError').hidden = false;
        $('setupError').textContent = e.message;
      }
    } finally {
      $('startBtn').disabled = false;
      $('startSpinner').hidden = true;
      $('startBtnLabel').innerHTML = '<i class="fa-solid fa-play"></i> Start Interview';
    }
  }

  function beginSession(r, fresh, intro) {
    S.sid = r.session_id;
    S.role = r.role;
    S.interviewType = r.interview_type || S.interviewType;
    S.resumeUsed = !!r.resume_used;
    S.ended = false;
    S.min = r.progress.min;
    S.max = r.progress.max;
    show('stage');
    resizeCanvas();
    $('statusDot').classList.add('on');
    $('statusTitle').textContent = 'Interview in progress';
    $('statusRole').textContent = `${r.role} · ${TYPE_LABELS[S.interviewType] || 'Mixed'}`;
    $('typePill').textContent = TYPE_LABELS[S.interviewType] || 'Mixed';
    $('resumePill').hidden = !S.resumeUsed;
    startTimer();
    if (r.performance) updatePerformance(r.performance, r.last_evaluation);
    else updatePerformance(null);
    const n = { ...r.next };
    n.spoken = intro ? `${intro} ${n.spoken}` : `Welcome back. Let us continue. ${n.question}`;
    present(n, r.progress);
  }

  /* ---------- presenting questions ---------- */
  async function present(n, progress) {
    S.question = n;
    S.qIndex = n.index;
    setError('');
    $('qTopic').textContent = n.topic || 'AI Question';
    $('questionText').textContent = n.question;
    $('diffPill').textContent = n.difficulty_label;
    $('qCounter').textContent = `Question ${n.index} of up to ${S.max}`;
    $('transcript').innerHTML = '<i>Your spoken or typed answer will appear here.</i>';
    $('typeInput').value = '';
    const pct = Math.min(100, ((progress ? progress.asked : n.index - 1) / S.max) * 100);
    $('progBar').style.width = pct + '%';
    $('minMark').style.left = (S.min / S.max * 100) + '%';
    await speakThenListen(n.spoken || n.question);
  }

  async function speakThenListen(text) {
    stopListening(true);
    setPhase('speaking');
    try { await speech.speak(text); } catch { }
    if (S.ended || S.phase === 'processing') return;
    if (S.micOn && speech.recognitionSupported) {
      startListening();
    } else {
      setPhase('idle');
      $('typeBox').open = true;
      $('typeInput').focus();
    }
  }

  /* ---------- listening ---------- */
  async function startListening() {
    if (S.phase === 'processing' || S.ended) return;
    speech.cancelSpeech();
    setError('');
    if (!speech.recognitionSupported) {
      setPhase('idle');
      $('typeBox').open = true;
      return;
    }
    try {
      await speech.attachMic();
    } catch (e) {
      S.micOn = false;
      $('micToggle').classList.add('off');
      setPhase('idle');
      $('typeBox').open = true;
      setError(
        e.name === 'NotAllowedError'
          ? 'Microphone permission was denied. Allow it in your browser bar, or type your answer below.'
          : 'No microphone could be accessed. Please type your answer below.'
      );
      return;
    }
    setPhase('listening');
    $('transcript').innerHTML = '<i>Listening... speak naturally. Tap the mic when finished.</i>';
    speech.listen({
      onText: (fin, interim) => {
        $('transcript').innerHTML = esc(fin) + (interim ? ' <i>' + esc(interim) + '</i>' : '');
      },
      onError: code => {
        setPhase('idle');
        const m = {
          'not-allowed': 'Microphone permission was denied. Allow it or type your answer.',
          'audio-capture': 'No microphone was found. Please type your answer.',
          'network': 'Speech recognition could not reach the browser speech service. Please type your answer.',
          'not-supported': 'Speech recognition is not supported here. Please type your answer.',
        };
        setError(m[code] || `Speech recognition error (${code}). Tap the mic to retry or type your answer.`);
        $('typeBox').open = true;
      },
      onEnd: text => {
        if (S.phase !== 'listening') return;
        if (text.trim().length >= 2) submit(text.trim(), 'voice');
        else {
          setPhase('idle');
          $('transcript').innerHTML = '<i>Nothing heard. Tap the microphone to try again, or type your answer below.</i>';
        }
      },
    });
  }

  function stopListening(silent) {
    speech.stopListening(!!silent);
  }

  /* ---------- submit / handle ---------- */
  async function submit(text, mode) {
    if (S.phase === 'processing') return;
    S.pending = { text, mode };
    setPhase('processing');
    setError('');
    $('transcript').textContent = text;
    try {
      const r = await api(`/${S.sid}/answer`, {
        method: 'POST',
        body: { answer: text, input_mode: mode, question_index: S.qIndex },
      });
      S.pending = null;
      await handle(r);
    } catch (e) {
      setPhase('idle');
      if (e.status === 409) {
        setError(e.message + ' Reloading your interview...');
        setTimeout(resumeActive, 1200);
        return;
      }
      setError(e.message, e.retryable);
    }
  }

  async function handle(r) {
    if (r.status === 'unclear') {
      setPhase('speaking');
      $('transcript').innerHTML = '<i>' + esc(r.message) + '</i>';
      try { await speech.speak(r.message); } catch { }
      if (S.micOn && speech.recognitionSupported) startListening();
      else { setPhase('idle'); $('typeBox').open = true; }
      return;
    }
    updatePerformance(r.performance, r.evaluation);
    if (r.finished) {
      S.ended = true;
      if (S.timer) { clearInterval(S.timer); S.timer = null; }
      speech.releaseMic();
      $('progBar').style.width = '100%';
      setPhase('speaking');
      try { await speech.speak(r.closing); } catch { }
      setPhase('idle');
      renderReport(r.report);
      loadHistory();
      return;
    }
    await present(r.next, r.progress);
  }

  /* ---------- right column ---------- */
  function labelFor(v) {
    if (v >= 85) return ['Excellent!', 'Outstanding answers so far.'];
    if (v >= 70) return ['Very good!', 'Strong progress. Keep going.'];
    if (v >= 50) return ['Getting there', 'Solid base with room to improve.'];
    return ['Needs practice', 'Focus on fundamentals and examples.'];
  }

  function updatePerformance(p, ev) {
    const set = (id, v) => { $(id).textContent = v == null ? '--' : Math.round(v); };
    if (p && p.overall) {
      S.dims = p;
      const v = Math.round(p.overall);
      $('ringNum').textContent = v;
      $('ringFg').style.strokeDashoffset = 326.7 * (1 - v / 100);
      const [a, b] = labelFor(v);
      $('perfLabel').textContent = a;
      $('perfSub').textContent = b;
      set('mTech', p.technical);
      set('mComm', p.communication);
      set('mPs', p.problem_solving);
      set('mRel', p.relevance);
      drawRadar([p.technical, p.concepts, p.problem_solving, p.communication, p.relevance]);
    } else {
      ['ringNum', 'mTech', 'mComm', 'mPs', 'mRel'].forEach(i => { $(i).textContent = '--'; });
      $('ringFg').style.strokeDashoffset = 326.7;
      $('perfLabel').textContent = 'Just started';
      $('perfSub').textContent = 'Answer a question to see your score.';
      drawRadar([0, 0, 0, 0, 0]);
    }
    const li = [];
    if (ev && ev.score != null) {
      (ev.correct_points || []).slice(0, 2).forEach(t => li.push(`<li><em class="ok">&#10003;</em><span>${esc(t)}</span></li>`));
      (ev.missing_points || []).slice(0, 2).forEach(t => li.push(`<li><em class="warn">!</em><span>Missing: ${esc(t)}</span></li>`));
      (ev.incorrect_information || []).slice(0, 1).forEach(t => li.push(`<li><em class="bad">&#10007;</em><span>${esc(t)}</span></li>`));
      (ev.improvement_suggestions || []).slice(0, 1).forEach(t => li.push(`<li><em class="warn">&#8594;</em><span>${esc(t)}</span></li>`));
    }
    $('feedback').innerHTML = li.join('') || '<li class="muted">Feedback on your last answer appears here.</li>';
  }

  function drawRadar(vals) {
    const names = ['Technical', 'Concepts', 'Problem solving', 'Communication', 'Relevance'];
    const cx = 150, cy = 120, R = 85;
    const pt = (i, v) => {
      const a = -Math.PI / 2 + i * 2 * Math.PI / 5;
      return [cx + Math.cos(a) * R * v, cy + Math.sin(a) * R * v];
    };
    let s = '';
    [.33, .66, 1].forEach(l => {
      s += `<polygon points="${names.map((_, i) => pt(i, l).join(',')).join(' ')}" fill="none" stroke="rgba(96,165,250,.24)"/>`;
    });
    names.forEach((n, i) => {
      const [x, y] = pt(i, 1), [lx, ly] = pt(i, 1.28);
      s += `<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="rgba(96,165,250,.18)"/>` +
           `<text x="${lx}" y="${ly}" fill="#94a3b8" font-size="11" text-anchor="middle" dominant-baseline="middle">${n}</text>`;
    });
    const poly = vals.map((v, i) => pt(i, Math.max(.02, Math.min(1, (v || 0) / 100))).join(',')).join(' ');
    s += `<polygon points="${poly}" fill="rgba(37,99,235,.35)" stroke="#3b82f6" stroke-width="2"/>`;
    vals.forEach((v, i) => {
      const [x, y] = pt(i, Math.max(.02, Math.min(1, (v || 0) / 100)));
      s += `<circle cx="${x}" cy="${y}" r="3.5" fill="#22d3ee"/>`;
    });
    $('radar').innerHTML = s;
  }

  /* ---------- report ---------- */
  function renderReport(rep) {
    show('report');
    $('statusDot').classList.remove('on');
    $('statusTitle').textContent = 'Interview complete';
    $('statusRole').textContent = rep.role;
    const sc = rep.scores || {};
    const ex = rep.score_explanations || {};
    const c = rep.counts || { total: 0, correct: 0, partial: 0, incorrect: 0 };
    const li = a => (a && a.length) ? a.map(x => `<li>${esc(x)}</li>`).join('') : '<li class="muted">Nothing notable.</li>';
    const reasons = {
      max_reached: 'You completed the full interview.',
      enough_assessed: 'Enough answers were collected to assess your level.',
      poor_fundamentals: 'The interview stopped early after a fundamentals check.',
      poor_performance: 'The interview stopped early so you can focus on improvement.',
      user_ended: 'You ended the interview early.',
    };
    const mk = (t, k, v) => `<div><small class="muted">${t}</small><b>${Math.round(v || 0)}<small>/100</small></b><p>${esc(ex[k] || '')}</p></div>`;
    const pts = rep.difficulty_progression || [];
    const W = 440, H = 155;
    const x = i => 36 + (pts.length > 1 ? i * (W - 60) / (pts.length - 1) : 0);
    const y = d => H - 22 - (d - 1) * 28;
    const chart = pts.length
      ? `<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:560px"><polyline fill="none" stroke="#3b82f6" stroke-width="2.5" points="${pts.map((p, i) => x(i) + ',' + y(p.difficulty)).join(' ')}"/>${pts.map((p, i) => `<circle cx="${x(i)}" cy="${y(p.difficulty)}" r="4.5" fill="${p.score >= 8 ? '#34d399' : p.score >= 5 ? '#f59e0b' : '#ef4444'}"><title>Q${p.q}: difficulty ${p.difficulty}, score ${p.score}/10</title></circle><text x="${x(i)}" y="${H - 5}" fill="#94a3b8" font-size="9" text-anchor="middle">${p.q}</text>`).join('')}<text x="2" y="${y(5)}" fill="#94a3b8" font-size="9">Exp</text><text x="2" y="${y(1)}" fill="#94a3b8" font-size="9">Basic</text></svg>`
      : '<p class="muted">No progression data.</p>';

    const typeLabel = TYPE_LABELS[rep.interview_type] || 'Mixed (Adaptive)';
    updatePerformance(sc, null);
    $('report').innerHTML = `
      <div class="glass rep-card">
        <div class="rep-head">
          <div>
            <small class="muted">Overall interview score</small>
            <div class="big-score">${Math.round(sc.overall || 0)}<small>/100</small></div>
          </div>
          <div>
            <b>${esc(rep.role)}</b> &middot; ${c.total} questions<br>
            <span class="muted">${esc(reasons[rep.end_reason] || '')}</span><br>
            <span class="pill meta">${esc(typeLabel)}</span>
            <span class="pill meta">${esc(rep.level || 'junior')}</span>
            ${rep.resume_used ? '<span class="pill meta">Resume-based</span>' : ''}
            <span class="pill correct">${c.correct} correct</span>
            <span class="pill partial">${c.partial} partial</span>
            <span class="pill incorrect">${c.incorrect} incorrect</span>
          </div>
        </div>
      </div>
      <div class="glass rep-card">
        <h2>Scores and why</h2>
        <div class="score-grid">
          ${mk('Overall', 'overall', sc.overall)}
          ${mk('Technical knowledge', 'technical', sc.technical)}
          ${mk('Communication', 'communication', sc.communication)}
          ${mk('Problem solving', 'problem_solving', sc.problem_solving)}
          ${mk('Answer relevance', 'relevance', sc.relevance)}
        </div>
      </div>
      <div class="glass rep-card">
        <h2>Final assessment</h2>
        <p>${esc(rep.final_assessment || '')}</p>
        ${rep.source === 'computed' ? '<small class="muted" style="display:block;margin-top:8px">Note: Summary text was computed from your evaluated question scores because the narrative AI call was temporarily unavailable.</small>' : ''}
      </div>
      <div class="cols">
        <div class="glass rep-card"><h2>Strong areas</h2><ul>${li(rep.strong_areas)}</ul></div>
        <div class="glass rep-card"><h2>Weak areas</h2><ul>${li(rep.weak_areas)}</ul></div>
        <div class="glass rep-card"><h2>Topics to improve</h2><ul>${li(rep.topics_to_improve)}</ul></div>
      </div>
      <div class="glass rep-card">
        <h2>Difficulty progression</h2>
        ${chart}
        <small class="muted">Green = strong, amber = partial, red = weak answer.</small>
      </div>
      <div class="glass rep-card">
        <h2>Recommended learning roadmap</h2>
        <div class="road">${(rep.learning_roadmap || []).map(p => `<div><b>${esc(p.phase)}</b>: ${esc(p.focus)}<ul>${li(p.actions)}</ul></div>`).join('')}</div>
      </div>
      <div class="glass rep-card">
        <h2>Question by question</h2>
        ${(rep.questions || []).map(q => {
          const cp = q.correct_points || [];
          const mp = q.missing_points || [];
          const inc = q.incorrect_information || [];
          const sug = q.improvement_suggestions || [];
          return `<details class="qa"><summary><span>Q${q.index}. ${esc(q.question)}</span><span class="pill ${esc(q.verdict)}">${q.score}/10</span></summary><div class="body"><div><b>Your answer:</b> ${esc(q.answer)}</div>` +
            (cp.length ? `<div><b class="ok">Correct:</b> ${esc(cp.join('; '))}</div>` : '') +
            (mp.length ? `<div><b class="warn">Missing:</b> ${esc(mp.join('; '))}</div>` : '') +
            (inc.length ? `<div><b class="bad">Incorrect:</b> ${esc(inc.join('; '))}</div>` : '') +
            (sug.length ? `<div><b>Suggestions:</b> ${esc(sug.join('; '))}</div>` : '') +
            `<div><b>A stronger answer:</b> ${esc(q.better_answer || '')}</div></div></details>`;
        }).join('')}
      </div>
      <div class="rep-actions">
        <button type="button" class="btn primary" id="again"><i class="fa-solid fa-rotate-right"></i> Start a new interview</button>
        <button type="button" class="btn" onclick="window.print()"><i class="fa-solid fa-print"></i> Print / save as PDF</button>
        <a class="btn ghost" href="Progress-Dashboard.html"><i class="fa-solid fa-chart-line"></i> View Dashboard</a>
      </div>`;

    $('again').onclick = () => {
      $('statusTitle').textContent = 'Ready to begin';
      $('statusRole').textContent = 'Configure your mock interview to start';
      resetTimer();
      S.sid = null;
      show('setup');
      loadHistory();
      checkActive();
    };
  }

  /* ---------- history / resume ---------- */
  async function loadHistory() {
    try {
      const { interviews } = await api('/history');
      $('doneCount').textContent = interviews.filter(i => i.status === 'completed').length;
      $('histList').innerHTML = interviews.length
        ? interviews.map(i => {
            const typeTag = TYPE_LABELS[i.interview_type] || 'Mixed';
            const dateStr = i.created_at ? new Date(i.created_at).toLocaleDateString() : '';
            const cls = i.status === 'completed' ? '' : 'non-clickable';
            return `<li class="${cls}" data-id="${esc(i.id)}" data-st="${esc(i.status)}">` +
              `<span>${esc(i.role)}<small>${esc(dateStr)} &middot; ${esc(typeTag)} &middot; ${i.total_questions} Qs</small></span>` +
              `<b class="hscore">${i.overall_score != null ? Math.round(i.overall_score) : esc(i.status)}</b></li>`;
          }).join('')
        : '<li class="muted non-clickable">No interviews yet. Start your first session!</li>';
    } catch (e) {
      $('histList').innerHTML = `<li class="muted non-clickable">${esc(e.message)}</li>`;
    }
  }

  $('histList').onclick = async e => {
    const li = e.target.closest('li[data-id]');
    if (!li || li.dataset.st !== 'completed') return;
    try {
      const r = await api(`/${li.dataset.id}/report`);
      renderReport(r.report);
    } catch (err) {
      alert(err.message);
    }
  };

  async function resumeActive() {
    try {
      const { session } = await api('/active');
      if (session) beginSession(session, false);
    } catch (e) {
      setError(e.message);
    }
  }

  async function checkActive() {
    try {
      const { session } = await api('/active');
      if (session) {
        $('resumeBox').hidden = false;
        $('resumeRole').textContent = session.role;
        $('resumeBtn').onclick = () => {
          $('resumeBox').hidden = true;
          beginSession(session, false);
        };
      } else {
        $('resumeBox').hidden = true;
      }
    } catch { }
  }

  /* ---------- controls ---------- */
  $('startBtn').onclick = startInterview;
  $('micBig').onclick = () => {
    if (S.phase === 'listening') stopListening(false);
    else if (S.phase === 'speaking') { speech.cancelSpeech(); startListening(); }
    else if (S.phase === 'idle') { S.micOn = true; $('micToggle').classList.remove('off'); startListening(); }
  };
  $('micToggle').onclick = () => {
    S.micOn = !S.micOn;
    $('micToggle').classList.toggle('off', !S.micOn);
    if (!S.micOn) {
      stopListening(true);
      if (S.phase === 'listening') setPhase('idle');
      $('typeBox').open = true;
      $('transcript').innerHTML = '<i>Microphone is off. Type your answer below.</i>';
    }
  };
  $('repeatBtn').onclick = () => {
    if (S.question && S.phase !== 'processing') speakThenListen(S.question.question);
  };
  function sendTypedAnswer() {
    const t = $('typeInput').value.trim();
    if (t.length < 2) return;
    stopListening(true);
    speech.cancelSpeech();
    submit(t, 'text');
  }
  $('sendText').onclick = sendTypedAnswer;
  $('typeInput').addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      sendTypedAnswer();
    }
  });
  $('retryBtn').onclick = () => {
    if (S.pending) submit(S.pending.text, S.pending.mode);
  };

  async function endInterview() {
    if (!S.sid || S.ended) return;
    if (!confirm('End the interview now? A report will be created from the answers you have given.')) return;
    stopListening(true);
    speech.cancelSpeech();
    setPhase('processing');
    try {
      const r = await api(`/${S.sid}/end`, { method: 'POST' });
      S.ended = true;
      resetTimer();
      speech.releaseMic();
      setPhase('idle');
      if (r.report) {
        renderReport(r.report);
        loadHistory();
        checkActive();
      } else {
        alert(r.message || 'Interview ended.');
        show('setup');
        checkActive();
      }
    } catch (e) {
      setPhase('idle');
      setError(e.message, false);
    }
  }
  $('endBtn').onclick = $('endBtn2').onclick = endInterview;
  $('navHistory').onclick = e => {
    e.preventDefault();
    if (!S.sid || S.ended) show('setup');
    $('pastCol').scrollIntoView({ behavior: 'smooth' });
  };
  $('logoutBtn').onclick = async () => {
    speech.cancelSpeech();
    speech.releaseMic();
    try { await requestJson('/api/logout', { method: 'POST' }); } catch { }
    window.location.href = '/frontend/home.html';
  };
  addEventListener('beforeunload', () => { speech.cancelSpeech(); speech.releaseMic(); });

  /* ---------- init ---------- */
  buildSetup();
  show('setup');
  drawRadar([0, 0, 0, 0, 0]);
  (async () => {
    const ok = await verifyAuth();
    if (!ok) return;
    await Promise.all([loadRolesConfig(), checkInterviewHealth(), loadSavedResume(), loadHistory(), checkActive()]);
  })();
})();
