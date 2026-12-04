/* =====================================================================
   Fond FishGuard : une scene sous-marine animee. Rayons de lumiere,
   bulles, algues qui ondulent, poissons qui nagent en banc lache... et de
   temps en temps un hamecon appate descend, un poisson mord, se debat et
   se fait remonter.

   Une seule animation pour tout le site : chaque page a un
   <canvas id="oceanBg">, ce script (charge par _theme.html) le remplit.
   Les couleurs de l'eau suivent le theme (--eau-haut / --eau-bas si le
   theme les definit, sinon tirees de --bg). prefers-reduced-motion : une
   seule image fixe.
   ===================================================================== */
(function(){
  function demarrer(){
    var canvas = document.getElementById('oceanBg');
    if(!canvas || canvas.dataset.fgOcean) return;
    canvas.dataset.fgOcean = '1';
    var ctx = canvas.getContext('2d');
    var root = document.documentElement;
    var calme = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    var W = 0, H = 0, DPR = 1, t = 0;
    var decor = document.createElement('canvas'), dctx = decor.getContext('2d');
    var C = {};                       // couleurs du theme affiche

    // ---------------------------------------------------------------- outils
    function rnd(a, b){ return a + Math.random() * (b - a); }
    function clamp(v, a, b){ return v < a ? a : v > b ? b : v; }
    function hex(h){
      h = (h || '').trim().replace('#', '');
      if(h.length === 3) h = h.replace(/(.)/g, '$1$1');
      var n = parseInt(h.slice(0, 6), 16);
      return isNaN(n) ? [20, 40, 60] : [n >> 16 & 255, n >> 8 & 255, n & 255];
    }
    function mix(a, b, k){ return [0, 1, 2].map(function(i){ return Math.round(a[i] + (b[i] - a[i]) * k); }); }
    function rgba(c, a){ return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (a == null ? 1 : a) + ')'; }
    function angleDiff(a, b){ var d = b - a; while(d > Math.PI) d -= 2 * Math.PI; while(d < -Math.PI) d += 2 * Math.PI; return d; }

    function lireTheme(){
      var cs = getComputedStyle(root), v = function(n){ return cs.getPropertyValue(n).trim(); };
      var clair = root.getAttribute('data-theme') === 'light';
      var bg = hex(v('--bg') || (clair ? '#F5F9FB' : '#17101D'));
      C.clair = clair;
      C.haut = v('--eau-haut') ? hex(v('--eau-haut')) : (clair ? mix(bg, [255, 255, 255], .55) : mix(bg, [40, 110, 140], .22));
      C.bas = v('--eau-bas') ? hex(v('--eau-bas')) : (clair ? mix(bg, [96, 176, 206], .38) : mix(bg, [0, 0, 0], .45));
      C.lumiere = clair ? [255, 255, 255] : [150, 220, 240];
      C.algue = clair ? mix(C.bas, [30, 110, 100], .45) : mix(C.bas, [40, 120, 110], .55);
      C.sable = clair ? mix(C.bas, [230, 220, 190], .45) : mix(C.bas, [70, 60, 50], .5);
      dessinerDecor();
    }

    // ------------------------------------------------- decor fixe (hors ecran)
    var rochers = [], algues = [];
    function preparerFond(){
      rochers = [];
      for(var i = 0; i < Math.ceil(W / 260); i++)
        rochers.push({x: rnd(0, W), r: rnd(30, 90), h: rnd(.45, .8)});
      algues = [];
      var n = Math.max(6, Math.round(W / 130));
      for(var j = 0; j < n; j++)
        algues.push({x: rnd(0, W), h: rnd(70, Math.min(260, H * .32)), l: rnd(5, 11),
          ph: rnd(0, 6.28), v: rnd(.5, .9), z: rnd(.35, 1)});
      algues.sort(function(a, b){ return a.z - b.z; });
    }

    function dessinerDecor(){
      decor.width = W * DPR; decor.height = H * DPR;
      dctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      var g = dctx.createLinearGradient(0, 0, 0, H);
      g.addColorStop(0, rgba(C.haut));
      g.addColorStop(.55, rgba(mix(C.haut, C.bas, .55)));
      g.addColorStop(1, rgba(C.bas));
      dctx.fillStyle = g; dctx.fillRect(0, 0, W, H);
      // halo de surface
      var s = dctx.createRadialGradient(W * .5, -H * .2, 0, W * .5, -H * .2, H * .9);
      s.addColorStop(0, rgba(C.lumiere, C.clair ? .55 : .12));
      s.addColorStop(1, rgba(C.lumiere, 0));
      dctx.fillStyle = s; dctx.fillRect(0, 0, W, H);
      // fond sableux et rochers
      var y0 = H - 46;
      dctx.fillStyle = rgba(C.sable, C.clair ? .55 : .7);
      dctx.beginPath(); dctx.moveTo(0, H);
      for(var x = 0; x <= W; x += 40) dctx.lineTo(x, y0 + Math.sin(x * .012) * 10 + Math.sin(x * .031) * 4);
      dctx.lineTo(W, H); dctx.closePath(); dctx.fill();
      rochers.forEach(function(r){
        var rg = dctx.createLinearGradient(0, H - r.r * r.h - 30, 0, H);
        rg.addColorStop(0, rgba(mix(C.bas, C.clair ? [120, 150, 160] : [90, 90, 100], .4), C.clair ? .45 : .7));
        rg.addColorStop(1, rgba(mix(C.bas, [0, 0, 0], C.clair ? .12 : .25), C.clair ? .55 : .8));
        dctx.fillStyle = rg;
        dctx.beginPath();
        for(var a = 0; a <= 12; a++){
          var ang = Math.PI + a / 12 * Math.PI, rr = r.r * (0.82 + 0.18 * Math.sin(a * 2.3 + r.x));
          var px = r.x + Math.cos(ang) * rr, py = H - 18 + Math.sin(ang) * rr * r.h;
          a === 0 ? dctx.moveTo(px, py) : dctx.lineTo(px, py);
        }
        dctx.closePath(); dctx.fill();
        dctx.fillStyle = rgba(C.lumiere, C.clair ? .25 : .06);
        dctx.beginPath(); dctx.ellipse(r.x - r.r * .2, H - 18 - r.r * r.h * .7, r.r * .45, r.r * r.h * .18, -.15, 0, 6.283); dctx.fill();
      });
    }

    // ------------------------------------------------------------- particules
    var bulles = [], neige = [];
    function bulle(y){ return {x: rnd(0, W), y: y == null ? rnd(0, H) : y, r: rnd(1.2, 4.2), v: rnd(18, 45), ph: rnd(0, 6.28)}; }
    function flocon(){ return {x: rnd(0, W), y: rnd(0, H), r: rnd(.6, 1.6), vx: rnd(-4, 4), vy: rnd(2, 7), a: rnd(.15, .45)}; }

    // ---------------------------------------------------------------- poissons
    var ESPECES = [
      {dos: [38, 92, 128], ventre: [226, 240, 246], ligne: [120, 190, 220], h: .34},   // sardine
      {dos: [24, 120, 130], ventre: [200, 240, 232], ligne: [90, 210, 200], h: .40},   // capitaine bleu-vert
      {dos: [210, 150, 40], ventre: [252, 232, 160], ligne: [255, 210, 110], h: .44},  // poisson jaune
      {dos: [70, 80, 110], ventre: [215, 220, 235], ligne: [150, 165, 210], h: .36},   // bar argente
      {dos: [200, 90, 70], ventre: [252, 214, 196], ligne: [250, 160, 130], h: .42}    // dorade rose
    ];
    var poissons = [];
    function poisson(depuisBord){
      var z = rnd(.35, 1), sens = Math.random() < .5 ? 0 : Math.PI;
      var e = ESPECES[Math.floor(Math.random() * ESPECES.length)];
      var f = {
        e: e, z: z, len: (W < 720 ? 28 : 40) * (0.7 + z * .9) * rnd(.85, 1.2),
        x: rnd(0, W), y: rnd(H * .12, H * .78),
        a: sens + rnd(-.2, .2), cap: sens, v: rnd(28, 55) * (.6 + z * .6),
        ph: rnd(0, 6.28), err: rnd(0, 100), pris: false, attire: false
      };
      if(depuisBord){ f.x = sens === 0 ? -f.len * 2 : W + f.len * 2; }
      return f;
    }

    function dessinerPoisson(f){
      var L = f.len, Hh = L * f.e.h, k = Math.sin(f.ph), c = Math.cos(f.ph);
      var alpha = (C.clair ? .14 : .16) + f.z * (C.clair ? .36 : .52);   // discrets : le texte passe avant
      ctx.save();
      ctx.translate(f.x, f.y);
      ctx.rotate(f.a);
      if(Math.cos(f.a) < 0 && !f.pris) ctx.scale(1, -1);   // le ventre reste en bas
      ctx.globalAlpha = alpha;
      var dos = rgba(f.e.dos), nageoire = rgba(mix(f.e.dos, f.e.ventre, .25), .75);

      // queue (vue de cote : elle s'elargit et se resserre en battant)
      var tx = -L * .40 - L * .24 * (.72 + .28 * c), ty = k * Hh * .12, ouv = .5 + .12 * c;
      ctx.fillStyle = nageoire;
      ctx.beginPath();
      ctx.moveTo(-L * .36, 0);
      ctx.quadraticCurveTo(-L * .46, -Hh * .1 + ty, tx, -Hh * ouv + ty);
      ctx.quadraticCurveTo(tx + L * .07, ty, tx, Hh * ouv + ty);
      ctx.quadraticCurveTo(-L * .46, Hh * .1 + ty, -L * .36, 0);
      ctx.fill();

      // nageoire dorsale et anale
      ctx.beginPath();
      ctx.moveTo(L * .12, -Hh * .42);
      ctx.quadraticCurveTo(-L * .02, -Hh * (.95 + .05 * k), -L * .22, -Hh * .3);
      ctx.closePath(); ctx.fill();
      ctx.beginPath();
      ctx.moveTo(-L * .04, Hh * .4);
      ctx.quadraticCurveTo(-L * .14, Hh * .72, -L * .26, Hh * .22);
      ctx.closePath(); ctx.fill();

      // corps, ombre dessus, clair dessous
      var g = ctx.createLinearGradient(0, -Hh * .55, 0, Hh * .5);
      g.addColorStop(0, rgba(mix(f.e.dos, [0, 0, 0], .2)));
      g.addColorStop(.45, dos);
      g.addColorStop(.62, rgba(mix(f.e.dos, f.e.ventre, .6)));
      g.addColorStop(1, rgba(f.e.ventre));
      ctx.fillStyle = g;
      var b = k * Hh * .05;                               // legere ondulation du corps
      ctx.beginPath();
      ctx.moveTo(L * .5, 0);
      ctx.bezierCurveTo(L * .42, -Hh * .58, L * .02, -Hh * .62, -L * .3, -Hh * .2 + b);
      ctx.quadraticCurveTo(-L * .38, -Hh * .1 + b, -L * .4, b);
      ctx.quadraticCurveTo(-L * .38, Hh * .1 + b, -L * .3, Hh * .18 + b);
      ctx.bezierCurveTo(L * .02, Hh * .56, L * .4, Hh * .5, L * .5, 0);
      ctx.fill();

      // ligne laterale et reflet
      ctx.strokeStyle = rgba(f.e.ligne, .55); ctx.lineWidth = Math.max(.6, L * .02);
      ctx.beginPath(); ctx.moveTo(L * .26, -Hh * .08); ctx.quadraticCurveTo(0, -Hh * .02, -L * .34, b * .8); ctx.stroke();
      ctx.fillStyle = 'rgba(255,255,255,.22)';
      ctx.beginPath(); ctx.ellipse(L * .1, -Hh * .25, L * .22, Hh * .08, -.08, 0, 6.283); ctx.fill();

      // ouie, nageoire pectorale qui rame, oeil
      ctx.strokeStyle = rgba(mix(f.e.dos, [0, 0, 0], .3), .5); ctx.lineWidth = Math.max(.5, L * .018);
      ctx.beginPath(); ctx.arc(L * .3, 0, Hh * .32, 1.9, 4.4, true); ctx.stroke();
      ctx.save();
      ctx.translate(L * .2, Hh * .14); ctx.rotate(.5 + Math.sin(f.ph * 1.4) * .45);
      ctx.fillStyle = nageoire;
      ctx.beginPath(); ctx.ellipse(-L * .07, 0, L * .1, Hh * .1, 0, 0, 6.283); ctx.fill();
      ctx.restore();
      ctx.fillStyle = '#F7FBFC';
      ctx.beginPath(); ctx.arc(L * .36, -Hh * .1, Hh * .12, 0, 6.283); ctx.fill();
      ctx.fillStyle = '#0B1620';
      ctx.beginPath(); ctx.arc(L * .375, -Hh * .1, Hh * .075, 0, 6.283); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,255,.9)';
      ctx.beginPath(); ctx.arc(L * .39, -Hh * .13, Hh * .025, 0, 6.283); ctx.fill();
      ctx.restore();
    }

    // ----------------------------------------------------------------- hamecon
    // L'hamecon plombe est un objet physique : il arrive du lancer avec de
    // l'elan, entre dans l'eau, est freine par la trainee et coule a vitesse
    // limite jusqu'a sa profondeur, ou il ralentit en douceur. La ligne relie le
    // point d'entree a l'hamecon par une courbe dont la forme ne depend que de
    // grandeurs qui varient en continu (mou, courant, mouvement du plomb) : elle
    // traine derriere le plomb pendant qu'il coule, garde un ventre souple tant
    // qu'elle est molle, et se tend progressivement a la touche.
    var ham = {etat: 'attente', minuteur: rnd(3, 6), x: 0, y: -40, vx: 0, vy: 0, ex: 0, sens: 1,
               mou: 0, cible: null, lutte: 0, rond: [], prof: 0, vit: 0, entree: false, bx: 0, by: 0};

    function lisse(v, cible, vitesse, dt){ return v + (cible - v) * (1 - Math.exp(-vitesse * dt)); }

    function choisirCible(){
      var ok = poissons.filter(function(f){ return !f.pris && f.z > .6 && f.x > W * .2 && f.x < W * .8; });
      return ok.length ? ok[Math.floor(Math.random() * ok.length)] : null;
    }

    function lancer(c){
      var h = ham;
      h.cible = c; c.app = null; c.mord = false;
      h.sens = Math.random() < .5 ? 1 : -1;
      h.prof = clamp(c.y + rnd(-30, 30), H * .22, H * .68);
      var entree = clamp(c.x - h.sens * rnd(110, 170), 40, W - 40);
      // le plomb arrive d'au-dessus de l'eau, en fin de trajectoire de lancer
      h.vx = h.sens * rnd(170, 210); h.vy = 150;
      h.x = entree - h.vx * .3; h.y = -h.vy * .3 - 300 * .09 / 2 - 10;
      h.ex = entree; h.mou = 0; h.vit = 0; h.tension = 0;
      h.etat = 'lancer'; h.minuteur = 0; h.entree = false;
    }

    // Points de controle de la ligne sous l'eau (courbe de Bezier cubique).
    function ligne(){
      var h = ham, ex = h.ex + Math.sin(t * .9) * 3 + Math.sin(t * 1.7) * 1.5, ey = 0, px = h.x, py = h.y;   // la houle balance le point d'entree
      var dx = ex - px, dy = ey - py, L = Math.hypot(dx, dy) || 1;
      var ux = dx / L, uy = dy / L;                                  // de l'hamecon vers la surface
      // la ligne part a l'arriere du plomb quand il bouge vite
      var v = Math.hypot(h.vx, h.vy), w = clamp(v / 160, 0, .75) * (1 - h.tension);   // tendue : droite
      var tx = ux * (1 - w) - (v ? h.vx / v : 0) * w, ty = uy * (1 - w) - (v ? h.vy / v : 0) * w;
      var tl = Math.hypot(tx, ty) || 1; tx /= tl; ty /= tl;
      // ventre : le mou, pousse par le courant qui va et vient lentement
      var ventre = (h.mou * (.85 + .25 * Math.sin(t * .33)) + 6 * Math.sin(t * .21)) * (1 - .9 * h.tension);
      var k = L * .33;
      return {
        x0: ex, y0: ey,
        x1: ex + ventre * .55, y1: ey + k + h.mou * .35,
        x2: px + tx * k + ventre, y2: py + ty * k,
        x3: px, y3: py
      };
    }

    function majHamecon(dt){
      var h = ham;
      if(h.etat === 'attente'){
        h.minuteur -= dt;
        if(h.minuteur <= 0){
          var c = choisirCible();
          if(!c){ h.minuteur = 1; return; }
          lancer(c);
        }
        return;
      }
      var sous = h.y > 0;
      h.tension = lisse(h.tension || 0, h.etat === 'lutte' || h.etat === 'remonte' ? 1 : 0, 6, dt);
      if(h.etat === 'lancer' || h.etat === 'appat'){
        if(!sous){
          h.vy += 300 * dt;                                          // vol dans l'air
        } else {
          // trainee de l'eau : l'elan horizontal s'eteint, le plomb coule a vitesse limite
          // et ralentit en approchant de sa profondeur (la ligne arrete de filer)
          var cibleY = h.prof + (h.etat === 'appat' ? Math.sin(t * .8) * 3 : 0);
          var vyT = clamp((cibleY - h.y) * 1.1, -25, 75);
          h.vy = lisse(h.vy, vyT, h.etat === 'appat' ? 2 : 4.5, dt);
          h.vx = lisse(h.vx, Math.sin(t * .45) * 5, 1.6, dt);
          // pendant la descente la ligne filee forme un ventre ; une fois le plomb
          // pose, elle se tend sous son poids et redevient presque droite
          if(h.etat === 'lancer') h.mou = lisse(h.mou, clamp(h.prof * .3, 30, 120), .9, dt);
          else h.mou = lisse(h.mou, 0, .7, dt);
        }
        h.x += h.vx * dt; h.y += h.vy * dt;
        if(h.etat === 'lancer' && sous && Math.abs(h.y - h.prof) < 8 && Math.abs(h.vy) < 12){
          h.etat = 'appat'; h.minuteur = 20; h.pose = 0;
        }
      }
      // le point d'entree glisse lentement vers l'aplomb de l'hamecon
      if(sous) h.ex = lisse(h.ex, h.etat === 'lancer' ? h.x - h.sens * 30 : h.x, h.etat === 'lancer' ? .12 : .45, dt);

      if(!h.entree && sous){                                         // eclaboussure a l'entree
        h.entree = true;
        h.rond.push({x: h.x, r: 4, a: .7});
        for(var e = 0; e < 14; e++) bulles.push({x: h.x + rnd(-10, 10), y: rnd(4, 30), r: rnd(1, 3.5), v: rnd(20, 60), ph: rnd(0, 6.28)});
      }

      if(h.etat === 'appat'){
        h.minuteur -= dt; h.pose += dt;
        var f = h.cible;
        if(f && poissons.indexOf(f) < 0) f = h.cible = null;
        if(!f || h.minuteur <= 0){ if(f) f.app = null; h.cible = null; h.etat = 'remonte'; h.vit = 0; return; }
        // une fois la ligne calme, le poisson remarque le ver (il n'est pas aspire :
        // il vient de lui-meme, hesite, grignote, puis mord)
        if(!f.app && h.pose > 1.6){ f.app = 'curieux'; f.touches = Math.random() < .5 ? 1 : 2; }
        if(f.mord){
          f.mord = false; f.app = null; f.pris = true; h.etat = 'lutte'; h.lutte = 2.6;
          h.bx = h.x; h.by = h.y; h.cote = Math.cos(f.a) >= 0 ? 1 : -1;
          for(var i = 0; i < 10; i++) bulles.push({x: h.x + rnd(-8, 8), y: h.y + rnd(-6, 6), r: rnd(1, 3.2), v: rnd(40, 90), ph: rnd(0, 6.28)});
        }
      } else if(h.etat === 'lutte'){
        // ferrage : le mou est repris, le poisson tire par a-coups souples
        h.lutte -= dt;
        h.mou = lisse(h.mou, 0, 4, dt);
        // le poisson tire par saccades pour fuir : la ligne, tendue, s'incline vers lui
        var tir = Math.pow(Math.max(0, Math.sin(t * 4.6)), 3) + .5 * Math.pow(Math.max(0, Math.sin(t * 7.3 + 1)), 4);
        var gx = h.bx + h.cote * (22 + 30 * tir) + Math.sin(t * 1.7) * 6;
        var gy = h.by + 8 + 16 * tir;
        var ax = (gx - h.x) * 55 - h.vx * 10, ay = (gy - h.y) * 55 - h.vy * 10;
        if(tir > .8 && Math.random() < dt * 4) h.rond.push({x: h.ex, r: 3, a: .45});
        h.vx += ax * dt; h.vy += ay * dt;
        h.x += h.vx * dt; h.y += h.vy * dt;
        if(h.lutte <= 0){ h.etat = 'remonte'; h.vit = 0; }
      } else if(h.etat === 'remonte'){
        // on mouline : l'hamecon remonte le long de la ligne tendue, de plus en plus vite
        h.mou = lisse(h.mou, 0, 3, dt);
        h.vit = Math.min(h.vit + 260 * dt, 420);
        var rx = h.ex - h.x, ry = -80 - h.y, rl = Math.hypot(rx, ry) || 1;
        var lutteX = (h.cible && h.cible.pris) ? Math.sin(t * 4.2) * 30 : 0;
        h.vx = lisse(h.vx, rx / rl * h.vit + lutteX, 5, dt);
        h.vy = lisse(h.vy, ry / rl * h.vit, 5, dt);
        h.x += h.vx * dt; h.y += h.vy * dt;
        if(h.y < -50){
          if(h.cible){
            poissons.splice(poissons.indexOf(h.cible), 1);
            setTimeout(function(){ poissons.push(poisson(true)); }, rnd(1500, 4000));
          }
          h.cible = null; h.vit = 0; h.etat = 'attente'; h.minuteur = rnd(3, 5);
          return;
        }
      }
      // le poisson ferre suit l'hamecon, tete vers le haut, et se debat
      if(h.cible && h.cible.pris){
        var p = h.cible, vif = h.etat === 'lutte' ? 1 : .55, l = ligne();
        var dir = Math.atan2(h.y - l.y2, h.x - l.x2);
        p.a = dir + Math.PI + Math.sin(t * 11) * .35 * vif + Math.sin(t * 4.3) * .15;
        p.a = Math.atan2(Math.sin(p.a), Math.cos(p.a));
        p.a = -Math.PI / 2 + (p.a + Math.PI / 2) * .35;           // surtout tete vers le haut
        p.ph += dt * 22 * vif;
        p.x = h.x - Math.cos(p.a) * p.len * .5;
        p.y = h.y + 8 - Math.sin(p.a) * p.len * .5;
        if(Math.random() < dt * 6) bulles.push({x: p.x + rnd(-6, 6), y: p.y, r: rnd(1, 2.6), v: rnd(30, 70), ph: rnd(0, 6.28)});
      }
    }

    function dessinerHamecon(){
      var h = ham;
      // ronds dans l'eau a l'entree de la ligne
      for(var r = h.rond.length - 1; r >= 0; r--){
        var o = h.rond[r]; o.r += 1.2; o.a -= .012;
        if(o.a <= 0){ h.rond.splice(r, 1); continue; }
        ctx.strokeStyle = rgba(C.lumiere, o.a); ctx.lineWidth = 1.2;
        ctx.beginPath(); ctx.ellipse(o.x, 2, o.r, o.r * .25, 0, 0, 6.283); ctx.stroke();
      }
      if(h.etat === 'attente') return;
      ctx.strokeStyle = C.clair ? 'rgba(30,50,60,.38)' : 'rgba(220,235,240,.38)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      var hx, hy;                                                    // point d'ou pend l'hamecon
      if(h.y <= 0){
        ctx.moveTo(h.x - h.sens * 120, -90); ctx.lineTo(h.x, h.y);
        hx = h.x - h.sens * 120; hy = -90;
      } else {
        var l = ligne();
        ctx.moveTo(l.x0 - h.sens * 90, -80);   // la ligne remonte vers la canne
        ctx.lineTo(l.x0, l.y0);
        ctx.bezierCurveTo(l.x1, l.y1, l.x2, l.y2, l.x3, l.y3);
        hx = l.x2; hy = l.y2;
        if(Math.random() < .015 && h.etat !== 'remonte') h.rond.push({x: l.x0, r: 3, a: .3});
      }
      ctx.stroke();

      // plomb, hamecon et ver, dans le prolongement de la ligne
      var ang = Math.atan2(h.y - hy, h.x - hx) - Math.PI / 2;
      ctx.save();
      ctx.translate(h.x, h.y); ctx.globalAlpha = .7;
      ctx.rotate(clamp(ang, -1.2, 1.2));
      ctx.fillStyle = C.clair ? '#5B6670' : '#9AA6AE';
      ctx.beginPath(); ctx.ellipse(0, -16, 3.2, 4.5, 0, 0, 6.283); ctx.fill();
      var m = ctx.createLinearGradient(-6, 0, 6, 28);
      m.addColorStop(0, '#E8EEF2'); m.addColorStop(.5, '#8C99A3'); m.addColorStop(1, '#C9D2D8');
      ctx.strokeStyle = m; ctx.lineWidth = 2; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.arc(0, 0, 2.2, 0, 6.283); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, 2); ctx.lineTo(0, 24);
      ctx.arc(-6, 24, 6, 0, Math.PI * .95); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(-12, 24); ctx.lineTo(-12.5, 17); ctx.lineTo(-9.5, 20); ctx.stroke();
      if(!(h.cible && h.cible.pris)){
        ctx.strokeStyle = '#D9546A'; ctx.lineWidth = 3.4;
        ctx.beginPath(); ctx.moveTo(0, 10);
        for(var w = 1; w <= 6; w++)
          ctx.lineTo(Math.sin(t * 6 + w * 1.2) * (1.5 + w * .5) + (w > 3 ? (w - 3) * 1.5 : 0), 10 + w * 3.4);
        ctx.stroke();
        ctx.lineWidth = 1; ctx.strokeStyle = 'rgba(255,255,255,.35)';
        ctx.beginPath(); ctx.moveTo(-.6, 12); ctx.lineTo(-.4, 20); ctx.stroke();
      }
      ctx.restore();
    }

    // ----------------------------------------------------------- comportement
    function majPoisson(f, dt){
      if(f.pris) return;
      f.err += dt * .35;
      var cap = f.cap + Math.sin(f.err) * .32 + Math.sin(f.err * 2.7) * .12;
      var vit = f.v * (1 + .18 * Math.sin(f.err * 1.9));
      // le ver : le poisson le remarque, s'approche en flanant, hesite a distance,
      // donne un ou deux petits coups (l'appat bouge), puis mord franchement
      var vire = 2.2;
      if(f.app && ham.cible === f && ham.etat === 'appat'){
        var wx = ham.x, wy = ham.y + 18;
        var tx = f.x + Math.cos(f.a) * f.len * .5, ty = f.y + Math.sin(f.a) * f.len * .5;   // la bouche
        var d = Math.hypot(wx - tx, wy - ty), vers = Math.atan2(wy - f.y, wx - f.x);
        f.appT = (f.appT || 0) - dt;
        vire = 1.3;
        if(f.app === 'curieux'){
          cap = vers + Math.sin(f.err * 1.3) * .4 * clamp(d / 220, 0, 1);
          vit = f.v * (.55 + .35 * clamp(d / 220, 0, 1));
          if(d < f.len * 1.4){ f.app = 'hesite'; f.appT = rnd(.9, 1.8); }
        } else if(f.app === 'hesite'){
          cap = vers;
          vit = f.appT > 0 && f.recul > 0 ? -16 : clamp((d - f.len * .9) * 1.1, -10, 12);
          f.recul = (f.recul || 0) - dt;
          if(f.appT <= 0) f.app = 'pique';
        } else if(f.app === 'pique'){
          cap = vers; vire = 3;
          vit = 30 + f.v;
          if(d < 4 + f.len * .1){
            if(f.touches > 0){
              // petit coup de bouche : le ver tressaute, le poisson recule
              f.touches--; f.app = 'hesite'; f.appT = rnd(.8, 1.5); f.recul = .45;
              ham.vx += Math.cos(f.a) * 22; ham.vy += Math.sin(f.a) * 14 + 10;
            } else f.mord = true;
          }
        }
      }
      // fuite pendant qu'un autre se fait prendre
      if(ham.cible && ham.cible.pris && ham.cible !== f){
        var dx = f.x - ham.x, dy = f.y - ham.y, dd = Math.hypot(dx, dy);
        if(dd < 220){ cap = Math.atan2(dy, dx); vit = f.v * 2.6; }
      }
      // rester entre la surface et le fond
      if(f.y < H * .1) cap += .6 * (Math.cos(cap) >= 0 ? 1 : -1);
      if(f.y > H * .82) cap -= .6 * (Math.cos(cap) >= 0 ? 1 : -1);
      f.a += clamp(angleDiff(f.a, cap), -vire * dt, vire * dt);
      f.x += Math.cos(f.a) * vit * dt;
      f.y += Math.sin(f.a) * vit * dt;
      f.ph += dt * (6 + vit * .12);
      // sortie par un bord : revient de l'autre cote, a une autre profondeur
      var m = f.len * 2.5;
      if(f.x < -m || f.x > W + m){
        var n = poisson(true); poissons[poissons.indexOf(f)] = n;
      }
    }

    // --------------------------------------------------------------- dessin
    function dessinerRayons(){
      ctx.save();
      ctx.globalCompositeOperation = C.clair ? 'source-over' : 'lighter';
      for(var i = 0; i < 6; i++){
        var x0 = W * (i + .5) / 6 + Math.sin(t * .13 + i * 1.7) * 60;
        var w0 = 30 + 25 * Math.sin(i * 2.1), inc = 120 + 40 * Math.sin(i);
        var g = ctx.createLinearGradient(0, 0, 0, H * .85);
        var a = (C.clair ? .22 : .06) * (.6 + .4 * Math.sin(t * .4 + i * 2.3));
        g.addColorStop(0, rgba(C.lumiere, a)); g.addColorStop(1, rgba(C.lumiere, 0));
        ctx.fillStyle = g;
        ctx.beginPath(); ctx.moveTo(x0 - w0, 0); ctx.lineTo(x0 + w0, 0);
        ctx.lineTo(x0 + inc + w0 * 2.4, H * .85); ctx.lineTo(x0 + inc - w0 * 1.2, H * .85); ctx.closePath(); ctx.fill();
      }
      // reflets ondulants sous la surface
      ctx.strokeStyle = rgba(C.lumiere, C.clair ? .45 : .12); ctx.lineWidth = 1.2;
      for(var r = 0; r < 3; r++){
        ctx.beginPath();
        for(var x = 0; x <= W; x += 16){
          var y = 8 + r * 10 + Math.sin(x * .02 + t * (1.1 + r * .3) + r) * 3 + Math.sin(x * .053 - t * .8) * 2;
          x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.stroke();
      }
      ctx.restore();
    }

    function dessinerAlgues(){
      algues.forEach(function(a){
        ctx.save();
        ctx.globalAlpha = (C.clair ? .2 : .32) + a.z * (C.clair ? .28 : .36);
        ctx.fillStyle = rgba(mix(C.algue, C.haut, (1 - a.z) * .5));
        var seg = 8, pts = [];
        for(var i = 0; i <= seg; i++){
          var k = i / seg, y = H - 20 - a.h * k;
          var x = a.x + Math.sin(t * a.v + a.ph + k * 2.2) * 18 * k * k + Math.sin(t * 1.7 + a.ph) * 3 * k;
          pts.push([x, y, a.l * (1 - k * .85)]);
        }
        ctx.beginPath();
        ctx.moveTo(pts[0][0] - pts[0][2], pts[0][1]);
        pts.forEach(function(p){ ctx.lineTo(p[0] - p[2], p[1]); });
        for(var j = pts.length - 1; j >= 0; j--) ctx.lineTo(pts[j][0] + pts[j][2], pts[j][1]);
        ctx.closePath(); ctx.fill();
        ctx.restore();
      });
    }

    function dessinerParticules(dt){
      ctx.fillStyle = rgba(C.clair ? [255, 255, 255] : [200, 230, 240], 1);
      neige.forEach(function(p){
        p.x += p.vx * dt; p.y += p.vy * dt;
        if(p.y > H) { p.y = -4; p.x = rnd(0, W); }
        if(p.x < 0) p.x = W; if(p.x > W) p.x = 0;
        ctx.globalAlpha = p.a; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.283); ctx.fill();
      });
      ctx.globalAlpha = 1;
      for(var i = bulles.length - 1; i >= 0; i--){
        var b = bulles[i];
        b.y -= b.v * dt; b.ph += dt * 3;
        var x = b.x + Math.sin(b.ph) * 2.5;
        if(b.y < -10){ if(bulles.length > 40) bulles.splice(i, 1); else bulles[i] = bulle(H + 10); continue; }
        ctx.strokeStyle = C.clair ? 'rgba(255,255,255,.85)' : 'rgba(190,230,245,.45)';
        ctx.fillStyle = C.clair ? 'rgba(255,255,255,.25)' : 'rgba(190,230,245,.08)';
        ctx.lineWidth = .9;
        ctx.beginPath(); ctx.arc(x, b.y, b.r, 0, 6.283); ctx.fill(); ctx.stroke();
        ctx.fillStyle = 'rgba(255,255,255,.8)';
        ctx.beginPath(); ctx.arc(x - b.r * .35, b.y - b.r * .35, b.r * .25, 0, 6.283); ctx.fill();
      }
    }

    function image(dt){
      t += dt;
      ctx.drawImage(decor, 0, 0, W, H);
      dessinerRayons();
      poissons.forEach(function(f){ majPoisson(f, dt); });
      majHamecon(dt);
      var tri = poissons.slice().sort(function(a, b){ return a.z - b.z; });
      tri.filter(function(f){ return f.z < .62; }).forEach(dessinerPoisson);   // poissons du fond
      dessinerAlgues();
      dessinerHamecon();
      tri.filter(function(f){ return f.z >= .62; }).forEach(dessinerPoisson);  // poissons proches
      dessinerParticules(dt);
    }

    // ------------------------------------------------------------- mise en place
    function redimensionner(){
      DPR = Math.min(window.devicePixelRatio || 1, 1.5);
      W = window.innerWidth; H = window.innerHeight;
      canvas.width = W * DPR; canvas.height = H * DPR;
      canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      preparerFond();
      lireTheme();
    }

    redimensionner();
    var nb = W < 720 ? 7 : 12;
    for(var i = 0; i < nb; i++) poissons.push(poisson(false));
    for(var j = 0; j < 22; j++) bulles.push(bulle());
    for(var k = 0; k < (W < 720 ? 30 : 60); k++) neige.push(flocon());

    var attente;
    window.addEventListener('resize', function(){ clearTimeout(attente); attente = setTimeout(redimensionner, 150); });
    window.addEventListener('fishguard-theme-changed', function(){ setTimeout(lireTheme, 0); });

    if(calme){ image(0); return; }
    // Demo : ?hamecon=1 lance tout de suite une partie de peche (captures).
    if(/[?&]hamecon=1/.test(location.search)) ham.minuteur = .5;
    var avant = performance.now();
    function boucle(now){
      var dt = Math.min((now - avant) / 1000, 1 / 20);
      avant = now;
      image(dt);
      requestAnimationFrame(boucle);
    }
    requestAnimationFrame(boucle);
  }

  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', demarrer);
  else demarrer();
})();
