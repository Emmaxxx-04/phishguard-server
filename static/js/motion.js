/* FishGuard : petites animations communes. Compteurs, progression du
   Security Check-up, et micro-animations (static/css/motion.css) : cascade
   a l'apparition, onde au clic, reflet des boutons pleins, chiffres qui
   defilent, vague circulaire au changement de theme.
   Tout est desactive si l'appareil demande moins d'animations (_theme.html
   ne pose alors pas html.fg-motion). Aucun appel reseau. */
(function(){
  var root = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var motion = !reduce && root.classList.contains('fg-motion');

  // Fait "monter" un nombre jusqu'a sa valeur (garde le suffixe, ex. "%").
  // decimales : nombre de chiffres apres la virgule (ecrits a la francaise).
  function countTo(el, to, suffix, decimales, depart){
    decimales = decimales || 0;
    function ecrire(v){ el.textContent = v.toFixed(decimales).replace('.', ',') + suffix; }
    if(reduce){ ecrire(to); return; }
    var from = depart != null ? depart : Number(el.dataset.fgFrom || 0), t0 = performance.now(), dur = 900;
    el.dataset.fgBusy = '1';
    (function step(t){
      var p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      ecrire(from + (to - from) * e);
      if(p < 1) requestAnimationFrame(step);
      else { el.dataset.fgBusy = ''; el.dataset.fgFrom = to; }
    })(t0);
  }

  // Score du Security Check-up : anime le chiffre a chaque nouveau calcul.
  var score = document.getElementById('scoreValue');
  if(score && 'MutationObserver' in window){
    new MutationObserver(function(){
      if(score.dataset.fgBusy) return;
      var m = /^(\d+)(\D*)$/.exec(score.textContent.trim());
      if(m) countTo(score, Number(m[1]), m[2]);
    }).observe(score, {childList:true, characterData:true, subtree:true});
  }

  // Security Check-up : barre de progression en direct au-dessus des questions.
  var questions = document.getElementById('questions');
  if(questions){
    var bar = document.createElement('div');
    bar.className = 'fg-progress';
    bar.innerHTML = '<div class="fg-progress-track"><div class="fg-progress-fill"></div></div><span class="fg-progress-text"></span>';
    questions.parentNode.insertBefore(bar, questions);
    var fill = bar.querySelector('.fg-progress-fill'), txt = bar.querySelector('.fg-progress-text');
    function update(){
      var boxes = questions.querySelectorAll('input[type=checkbox]');
      if(!boxes.length) return;
      var done = 0; boxes.forEach(function(b){ if(b.checked) done++; });
      var pct = Math.round(done / boxes.length * 100);
      fill.style.width = pct + '%';
      fill.style.background = pct >= 85 ? 'var(--safe)' : (pct >= 55 ? 'var(--warn)' : 'var(--danger)');
      txt.textContent = done + ' / ' + boxes.length + ' bonnes pratiques';
    }
    questions.addEventListener('change', update);
    if('MutationObserver' in window) new MutationObserver(update).observe(questions, {childList:true});
    update();
  }

  if(!motion) return;

  /* ---------- Apparition en cascade ---------- */
  // Meme liste que html.fg-entree dans motion.css.
  var BLOCS = '.lp-hero h1, .lp-hero .lead, .lp-hero .lp-acts, .lp-hero .note, .lp-demo, .lp-chiffres > div,' +
    ' .lp-sec h2, .lp-sec .intro, .lp-table tbody tr, .lp-etapes article, .lp-ou article, .lp-offre, .lp-fin,' +
    ' .page-header, .stat-card, .analytics-panel, .panel, .settings-card, .question-card, .score-panel,' +
    ' .msg-main .intro, .compose, .card';

  function chiffresDe(el){
    // "89 %", "0,3 %" : la partie numerique defile depuis zero.
    var b = el.querySelector('b'); if(!b) return;
    var m = /^(\d+)(?:,(\d+))?(.*)$/.exec(b.textContent);
    if(!m) return;
    var dec = m[2] ? m[2].length : 0, val = Number(m[1] + (dec ? '.' + m[2] : ''));
    b.style.minWidth = b.offsetWidth + 'px';
    countTo(b, val, m[3], dec, 0);
  }

  function reveler(el, i){
    el.style.setProperty('--fg-d', Math.min(i, 6) * 70 + 'ms');
    el.classList.remove('fg-attend');
    el.classList.add('fg-montre');
    if(el.parentNode && el.parentNode.classList && el.parentNode.classList.contains('lp-chiffres')) chiffresDe(el);
  }

  var blocs = [].filter.call(document.querySelectorAll(BLOCS), function(el){
    var p = el.parentElement && el.parentElement.closest(BLOCS);
    return !p; // un bloc dans un autre bloc apparait avec son parent
  });
  if('IntersectionObserver' in window){
    var io = new IntersectionObserver(function(entries){
      var vus = entries.filter(function(e){ return e.isIntersecting; }).map(function(e){ return e.target; });
      vus.sort(function(a, b){ return a.compareDocumentPosition(b) & 4 ? -1 : 1; });
      vus.forEach(function(el, i){ io.unobserve(el); reveler(el, i); });
    }, {rootMargin:'0px 0px -6% 0px', threshold:0.08});
    blocs.forEach(function(el){ el.classList.add('fg-attend'); io.observe(el); });
  }
  root.classList.remove('fg-entree');

  /* ---------- Onde au clic + reflet des boutons pleins ---------- */
  var CLIQUABLES = 'button, .btn, .lp-btn, .nav-btn, .action-btn, .nav-link, .chip, .period-chip, .fg-chip, .st-tab, .vt-btn';

  function positionner(el){
    if(getComputedStyle(el).position === 'static') el.style.position = 'relative';
  }

  document.addEventListener('pointerdown', function(ev){
    var el = ev.target.closest && ev.target.closest(CLIQUABLES);
    if(!el || el.disabled || el.closest('.fg-apercu')) return;
    positionner(el);
    var zone = el.querySelector(':scope > .fg-onde-zone');
    if(!zone){ zone = document.createElement('span'); zone.className = 'fg-onde-zone'; zone.setAttribute('aria-hidden', 'true'); el.appendChild(zone); }
    var r = el.getBoundingClientRect(), d = Math.hypot(Math.max(ev.clientX - r.left, r.right - ev.clientX), Math.max(ev.clientY - r.top, r.bottom - ev.clientY)) * 2;
    var o = document.createElement('span');
    o.className = 'fg-onde';
    o.style.cssText = 'width:' + d + 'px;height:' + d + 'px;left:' + (ev.clientX - r.left - d / 2) + 'px;top:' + (ev.clientY - r.top - d / 2) + 'px';
    zone.appendChild(o);
    setTimeout(function(){ o.remove(); }, 700);
  }, {passive:true});

  // Le reflet ne passe que sur les boutons pleins (fond opaque), quel que soit le theme.
  function plein(el){
    var m = /rgba?\(([^)]+)\)/.exec(getComputedStyle(el).backgroundColor);
    if(!m) return false;
    var p = m[1].split(','); return p.length < 4 || Number(p[3]) > 0.6;
  }
  document.addEventListener('pointerover', function(ev){
    if(ev.pointerType && ev.pointerType !== 'mouse') return;
    var el = ev.target.closest && ev.target.closest('button, .btn, .lp-btn, .action-btn');
    if(!el || el.disabled || el.closest('.fg-apercu, .lp-tabs, .sidebar') || el.classList.contains('theme-toggle')) return;
    if(!plein(el)){ el.classList.remove('fg-plein'); return; }
    positionner(el);
    if(!el.querySelector(':scope > .fg-reflet')){
      var s = document.createElement('span'); s.className = 'fg-reflet'; s.setAttribute('aria-hidden', 'true');
      el.insertBefore(s, el.firstChild);
      void s.offsetWidth;
    }
    el.classList.add('fg-plein');
  }, {passive:true});

  /* ---------- Menu mobile : ordre d'arrivee des liens ---------- */
  document.querySelectorAll('.sidebar').forEach(function(sb){
    sb.querySelectorAll('.nav-link').forEach(function(a, i){ a.style.setProperty('--fg-i', i); });
  });

  /* ---------- Icone de la page ouverte : son geste, puis de temps en temps ---------- */
  document.querySelectorAll('.sidebar .nav-link.active').forEach(function(a){
    function jouer(){
      if(document.hidden || a.matches(':hover')) return;
      a.classList.remove('fg-joue'); void a.offsetWidth; a.classList.add('fg-joue');
      setTimeout(function(){ a.classList.remove('fg-joue'); }, 1500);
    }
    setTimeout(jouer, 600);
    setInterval(jouer, 7000);
  });

  /* ---------- Exemple de l'accueil : le score defile a chaque onglet ---------- */
  var demoScore = document.getElementById('demoScore');
  if(demoScore && 'MutationObserver' in window){
    var dernier = parseInt(demoScore.textContent, 10) || 0;
    new MutationObserver(function(){
      if(demoScore.dataset.fgBusy) return;
      var v = parseInt(demoScore.textContent, 10);
      if(isNaN(v) || v === dernier) return;
      var de = dernier; dernier = v;
      var t = demoScore.firstChild; // le texte, avant le <small>/100</small>
      if(!t || t.nodeType !== 3) return;
      var t0 = performance.now();
      demoScore.dataset.fgBusy = '1';
      (function step(now){
        var p = Math.min(1, (now - t0) / 700), e = 1 - Math.pow(1 - p, 3);
        t.nodeValue = String(Math.round(de + (v - de) * e));
        if(p < 1) requestAnimationFrame(step); else demoScore.dataset.fgBusy = '';
      })(t0);
    }).observe(demoScore, {childList:true});
  }

  /* ---------- Changement de theme : vague circulaire depuis le clic ---------- */
  var dernierClic = null;
  document.addEventListener('pointerdown', function(ev){ dernierClic = {x:ev.clientX, y:ev.clientY, t:Date.now()}; }, {passive:true, capture:true});

  window.addEventListener('fishguard-theme-changed', function(){
    document.querySelectorAll('.theme-toggle').forEach(function(b){
      b.classList.remove('fg-tourne'); void b.offsetWidth; b.classList.add('fg-tourne');
      setTimeout(function(){ b.classList.remove('fg-tourne'); }, 700);
    });
  });

  if(window.fgTheme && document.startViewTransition){
    var choisir = window.fgTheme.choisir;
    window.fgTheme.choisir = function(id){
      var self = this, args = arguments;
      if(id === window.fgTheme.actuel()) return choisir.apply(self, args);
      var c = dernierClic && Date.now() - dernierClic.t < 1500 ? dernierClic : {x:innerWidth - 40, y:40};
      var rayon = Math.hypot(Math.max(c.x, innerWidth - c.x), Math.max(c.y, innerHeight - c.y));
      var vt;
      root.classList.add('fg-vague');
      try { vt = document.startViewTransition(function(){ choisir.apply(self, args); }); }
      catch(e){ root.classList.remove('fg-vague'); return choisir.apply(self, args); }
      vt.finished.then(function(){ root.classList.remove('fg-vague'); }, function(){ root.classList.remove('fg-vague'); });
      vt.ready.then(function(){
        root.animate({clipPath:['circle(0px at ' + c.x + 'px ' + c.y + 'px)', 'circle(' + rayon + 'px at ' + c.x + 'px ' + c.y + 'px)']},
          {duration:650, easing:'cubic-bezier(.4,0,.2,1)', pseudoElement:'::view-transition-new(root)'});
      }).catch(function(){});
    };
  }
})();
