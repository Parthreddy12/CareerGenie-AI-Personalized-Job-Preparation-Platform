/* Modular speech layer. interview.js only talks to this class, so a more reliable
   service (Azure, Google Cloud, Whisper...) can be added by replacing speak()/listen(). */
class SpeechService {
  constructor(opts = {}) {
    this.lang = opts.lang || 'en-US';
    this.rec = null; this.voice = null; this.stream = null; this.analyser = null; this.ctx = null; this.data = null;
    this.speaking = false; this._silenceTimer = null; this._stopRequested = false;
    if (this.synthesisSupported) {
      const pick = () => { this.voice = this._pickVoice(); };
      pick(); speechSynthesis.addEventListener?.('voiceschanged', pick);
    }
  }
  get recognitionSupported() { return !!(window.SpeechRecognition || window.webkitSpeechRecognition); }
  get synthesisSupported() { return 'speechSynthesis' in window; }

  _pickVoice() {
    const v = speechSynthesis.getVoices().filter(x => x.lang && x.lang.toLowerCase().startsWith('en'));
    const prefs = [/google.*(uk|us).*english/i, /natural|neural/i, /samantha|aria|jenny|zira|david/i, /en-in/i];
    for (const p of prefs) { const f = v.find(x => p.test(x.name) || p.test(x.lang)); if (f) return f; }
    return v[0] || null;
  }

  /* ---- Text to speech: resolves when finished (or immediately if unsupported) */
  speak(text) {
    return new Promise(resolve => {
      if (!this.synthesisSupported || !text) return resolve();
      this.cancelSpeech();
      const parts = text.match(/[^.!?]+[.!?]*\s*/g) || [text];   // sentence chunks avoid Chrome's long-utterance cut-off
      let i = 0; this.speaking = true;
      const next = () => {
        if (!this.speaking || i >= parts.length) { this.speaking = false; return resolve(); }
        const u = new SpeechSynthesisUtterance(parts[i++].trim());
        u.lang = this.lang; u.rate = 0.98; u.pitch = 1; if (this.voice) u.voice = this.voice;
        u.onend = next; u.onerror = () => { this.speaking = false; resolve(); };
        speechSynthesis.speak(u);
      };
      next();
    });
  }
  cancelSpeech() { this.speaking = false; if (this.synthesisSupported) speechSynthesis.cancel(); }

  /* ---- Microphone level (for the waveform) */
  async attachMic() {
    if (this.stream) return;
    if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error('no-mic-api'), { name: 'NotSupportedError' });
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    const AC = window.AudioContext || window.webkitAudioContext;
    if (AC) {
      this.ctx = new AC(); const src = this.ctx.createMediaStreamSource(this.stream);
      this.analyser = this.ctx.createAnalyser(); this.analyser.fftSize = 128; src.connect(this.analyser);
      this.data = new Uint8Array(this.analyser.frequencyBinCount);
    }
  }
  releaseMic() {
    this.stream?.getTracks().forEach(t => t.stop()); this.stream = null;
    this.ctx?.close?.(); this.ctx = null; this.analyser = null;
  }
  levels(n) {
    if (!this.analyser) return null;
    this.analyser.getByteFrequencyData(this.data);
    const out = [], step = Math.max(1, Math.floor(this.data.length / n));
    for (let i = 0; i < n; i++) out.push(this.data[i * step] / 255);
    return out;
  }

  /* ---- Speech to text. Does not interrupt: finishes after `silenceMs` of quiet or when stop() is called. */
  listen({ onText, onEnd, onError, silenceMs = 3500, noSpeechMs = 15000 }) {
    const R = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!R) return onError?.('not-supported');
    this.stopListening(true);
    const rec = this.rec = new R();
    rec.lang = this.lang; rec.continuous = true; rec.interimResults = true; rec.maxAlternatives = 1;
    let finalText = '', interim = '', errored = false; this._stopRequested = false;
    const arm = ms => { clearTimeout(this._silenceTimer); this._silenceTimer = setTimeout(() => { try { rec.stop(); } catch {} }, ms); };
    rec.onresult = e => {
      interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const r = e.results[i];
        if (r.isFinal) finalText += r[0].transcript + ' '; else interim += r[0].transcript;
      }
      onText?.(finalText.trim(), interim.trim()); arm(silenceMs);
    };
    rec.onerror = e => { if (e.error === 'aborted') return; errored = e.error !== 'no-speech'; if (errored) onError?.(e.error); };
    rec.onend = () => {
      clearTimeout(this._silenceTimer);
      if (this.rec !== rec) return;           // superseded or cancelled
      this.rec = null;
      if (!errored) onEnd?.((finalText + ' ' + interim).trim());
    };
    try { rec.start(); arm(noSpeechMs); } catch (e) { onError?.('start-failed'); }
  }
  stopListening(silent = false) {
    clearTimeout(this._silenceTimer);
    const r = this.rec; if (!r) return;
    if (silent) { this.rec = null; try { r.abort(); } catch {} } else { try { r.stop(); } catch {} }
  }
}
window.SpeechService = SpeechService;
