/* CareerGenie AI - Contact page
   Only job: a lightweight particle background. Pauses when the tab is
   hidden and draws static dots if the visitor prefers reduced motion. */
(function () {
    'use strict';

    /* Services dropdown: click / keyboard toggle (hover is handled in CSS) */
    var dd = document.querySelector('.dropdown');
    if (dd) {
        var toggle = dd.querySelector('.dropdown__toggle');
        function setOpen(open) {
            dd.classList.toggle('open', open);
            toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        }
        toggle.addEventListener('click', function () { setOpen(!dd.classList.contains('open')); });
        document.addEventListener('click', function (e) { if (!dd.contains(e.target)) setOpen(false); });
        document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setOpen(false); });
    }

    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var canvas = document.getElementById('particles');
    if (!canvas || !canvas.getContext) return;

    var ctx = canvas.getContext('2d');
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var particles = [];
    var w = 0, h = 0, running = true;

    function resize() {
        w = window.innerWidth;
        h = window.innerHeight;
        canvas.width = w * dpr;
        canvas.height = h * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

        var count = Math.round(Math.min(60, Math.max(20, (w * h) / 26000)));
        particles = [];
        for (var i = 0; i < count; i++) {
            particles.push({
                x: Math.random() * w,
                y: Math.random() * h,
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
                p.x += p.vx;
                p.y += p.vy;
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
