/* CareerGenie AI - About page
   1) 3D tilt on team cards (mouse only)
   2) Fallback for missing team photos (initials stay visible)
   3) Light particle background
   Motion is skipped when the visitor prefers reduced motion. */
(function () {
    'use strict';

    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var finePointer = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

    /* 1. Tilt */
    if (!reduceMotion && finePointer) {
        document.querySelectorAll('[data-tilt]').forEach(function (card) {
            var frame = null;
            card.addEventListener('mousemove', function (e) {
                if (frame) return;
                frame = requestAnimationFrame(function () {
                    var r = card.getBoundingClientRect();
                    var x = (e.clientX - r.left) / r.width - 0.5;
                    var y = (e.clientY - r.top) / r.height - 0.5;
                    card.style.transition = 'border-color .3s, box-shadow .3s';
                    card.style.transform = 'perspective(800px) rotateX(' + (-y * 12).toFixed(1) +
                        'deg) rotateY(' + (x * 14).toFixed(1) + 'deg) translateY(-5px)';
                    frame = null;
                });
            });
            card.addEventListener('mouseleave', function () {
                if (frame) { cancelAnimationFrame(frame); frame = null; }
                card.style.transition = 'transform .4s ease, border-color .3s, box-shadow .3s';
                card.style.transform = '';
            });
        });
    }

    /* 2. Broken photos */
    document.querySelectorAll('.avatar img').forEach(function (img) {
        function hide() { img.classList.add('is-broken'); }
        img.addEventListener('error', hide);
        if (img.complete && img.naturalWidth === 0) hide();
    });

    /* 3. Particles */
    var canvas = document.getElementById('particles');
    if (!canvas || !canvas.getContext) return;
    var ctx = canvas.getContext('2d');
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var particles = [], w = 0, h = 0, running = true;

    function resize() {
        w = window.innerWidth; h = window.innerHeight;
        canvas.width = w * dpr; canvas.height = h * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        var count = Math.round(Math.min(60, Math.max(20, (w * h) / 26000)));
        particles = [];
        for (var i = 0; i < count; i++) {
            particles.push({
                x: Math.random() * w, y: Math.random() * h,
                r: Math.random() * 1.6 + 0.4,
                vx: (Math.random() - 0.5) * 0.18,
                vy: -(Math.random() * 0.25 + 0.05),
                c: Math.random() > 0.5 ? '6,182,212' : '37,99,235'
            });
        }
    }

    function draw() {
        ctx.clearRect(0, 0, w, h);
        particles.forEach(function (p) {
            if (!reduceMotion) {
                p.x += p.vx; p.y += p.vy;
                if (p.y < -5) { p.y = h + 5; p.x = Math.random() * w; }
                if (p.x < -5) p.x = w + 5; else if (p.x > w + 5) p.x = -5;
            }
            ctx.beginPath();
            ctx.fillStyle = 'rgba(' + p.c + ',0.75)';
            ctx.shadowColor = 'rgba(' + p.c + ',0.9)';
            ctx.shadowBlur = 8;
            ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
            ctx.fill();
        });
        if (running && !reduceMotion) requestAnimationFrame(draw);
    }

    resize();
    draw();
    var timer;
    window.addEventListener('resize', function () {
        clearTimeout(timer);
        timer = setTimeout(function () { resize(); if (reduceMotion) draw(); }, 200);
    });
    document.addEventListener('visibilitychange', function () {
        running = !document.hidden;
        if (running && !reduceMotion) requestAnimationFrame(draw);
    });
})();
