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
        rg.addColorStop(0, rgba(mix(C.bas, C.clair ? [120, 150, 160] : [90, 90, 100], .4), .8));
        rg.addColorStop(1, rgba(mix(C.bas, [0, 0, 0], .25), .9));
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
      var alpha = (C.clair ? .22 : .2) + f.z * (C.clair ? .6 : .7);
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
    // La ligne est une vraie corde (integration de Verlet) : lancee de biais,
    // elle entre dans l'eau, l'hamecon plombe coule en arc en tirant la ligne
    // derriere lui, le courant la fait onduler et elle reste molle jusqu'a la
    // touche. Au ferrage on la ramene : elle se tend, puis remonte le poisson.
    var NOEUDS = 26;
    var ham = {etat: 'attente', minuteur: rnd(3, 6), x: 0, y: -40, cible: null, lutte: 0, balance: 0,
               corde: [], seg: 10, ax: 0, sens: 1, rond: []};

    function choisirCible(){
      var ok = poissons.filter(function(f){ return !f.pris && f.z > .6 && f.x > W * .2 && f.x < W * .8; });
      return ok.length ? ok[Math.floor(Math.random() * ok.length)] : null;
    }

    function lancer(c){
      var h = ham;
      h.cible = c; c.attire = true;
      h.sens = Math.random() < .5 ? 1 : -1;
      h.prof = clamp(c.y + rnd(-30, 30), H * .22, H * .68);
      // point d'entree dans l'eau, en amont de la cible : l'hamecon y arrivera en arc
      h.ax = clamp(c.x - h.sens * rnd(140, 220), 40, W - 40);
      var longueur = h.prof * 1.25 + 160;               // du mou : la ligne ne sera pas tendue
      h.seg = longueur / (NOEUDS - 1);
      h.corde = [];
      for(var i = 0; i < NOEUDS; i++){
        // la ligne arrive d'en haut, de biais, comme apres un lancer
        var k = i / (NOEUDS - 1);
        var x = h.ax - h.sens * (1 - k) * 60, y = -60 + k * 50;
        h.corde.push({x: x, y: y, px: x - h.sens * 3, py: y - 2});
      }
      var bout = h.corde[NOEUDS - 1];
      bout.px = bout.x - h.sens * 4.2; bout.py = bout.y - 1.2;   // elan horizontal du lancer
      h.etat = 'lancer'; h.minuteur = 0; h.entree = false;
    }

    function majCorde(dt, tirer){
      var h = ham, n = h.corde, f = dt * 60;
      var amort = Math.pow(h.etat === 'lancer' ? .985 : .95, f);
      var courant = Math.sin(t * .35) * .05 + .03;
      for(var i = 1; i < n.length; i++){
        var p = n[i], dernier = i === n.length - 1;
        var sous = p.y > 0;
        var vx = (p.x - p.px) * (sous ? amort : .995), vy = (p.y - p.py) * (sous ? amort : .995);
        p.px = p.x; p.py = p.y;
        var g = sous ? (dernier ? .085 : .02) : .25;            // la ligne flotte presque, le plomb coule
        if(dernier && h.etat !== 'lancer' && p.y >= h.prof) g = 0;
        p.x += vx + (sous ? courant * (i / n.length) : 0) * f;
        p.y += vy + g * f * f * .5;
      }
      // point d'entree : glisse un peu avec le courant
      n[0].x = h.ax + Math.sin(t * .4) * 6; n[0].y = -4;
      for(var it = 0; it < 14; it++){
        for(var j = 0; j < n.length - 1; j++){
          var a = n[j], b = n[j + 1];
          var dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || .001;
          if(d <= h.seg) continue;                              // une corde ne pousse pas : elle reste molle
          var diff = (d - h.seg) / d;
          var wa = j === 0 ? 0 : (j + 1 === n.length - 1 ? .8 : .5);
          var wb = j === 0 ? 1 : (j + 1 === n.length - 1 ? .2 : .5);
          a.x += dx * diff * wa; a.y += dy * diff * wa;
          b.x -= dx * diff * wb; b.y -= dy * diff * wb;
        }
      }
      var fin = n[n.length - 1];
      h.x = fin.x; h.y = fin.y;
    }

    function majHamecon(dt){
      var h = ham;
      if(h.etat === 'attente'){
        h.minuteur -= dt;
        if(h.minuteur <= 0){
          var c = choisirCible();
          if(!c){ h.minuteur = 2; return; }
          lancer(c);
        }
        return;
      }
      majCorde(dt);
      if(!h.entree && h.y > 0){                                 // eclaboussure a l'entree
        h.entree = true;
        h.rond.push({x: h.x, r: 4, a: .7});
        for(var e = 0; e < 14; e++) bulles.push({x: h.x + rnd(-10, 10), y: rnd(4, 30), r: rnd(1, 3.5), v: rnd(20, 60), ph: rnd(0, 6.28)});
      }
      var fin = h.corde[NOEUDS - 1];
      if(h.etat === 'lancer'){
        if(h.y >= h.prof){ fin.py = fin.y; fin.y = h.prof; h.etat = 'appat'; h.minuteur = 10; }
      } else if(h.etat === 'appat'){
        // l'appat se balance doucement au bout de la ligne
        fin.x += Math.sin(t * 1.3) * .15; fin.y = h.prof + Math.sin(t * 1.9) * 2;
        h.minuteur -= dt;
        var f = h.cible;
        if(!f || h.minuteur <= 0){ if(f) f.attire = false; h.cible = null; h.etat = 'remonte'; return; }
        if(Math.hypot(h.x - f.x, h.y + 10 - f.y) < f.len * .55){
          f.pris = true; f.attire = false; h.etat = 'lutte'; h.lutte = 1.8;
          for(var i = 0; i < 10; i++) bulles.push({x: h.x + rnd(-8, 8), y: h.y + rnd(-6, 6), r: rnd(1, 3.2), v: rnd(40, 90), ph: rnd(0, 6.28)});
        }
      } else if(h.etat === 'lutte'){
        // le poisson tire dans tous les sens pendant qu'on ferre : la ligne se tend
        h.lutte -= dt;
        fin.x += Math.sin(t * 13) * 2.2 + rnd(-1, 1);
        fin.y += Math.cos(t * 9) * 1.4 + .3;
        h.seg = Math.max(h.seg - dt * 6, Math.hypot(fin.x - h.ax, fin.y) / (NOEUDS - 1) * .98);
        if(h.lutte <= 0) h.etat = 'remonte';
      } else if(h.etat === 'remonte'){
        // on mouline : la ligne raccourcit de plus en plus vite
        h.vit = (h.vit || 0) + dt * 2.2;
        h.seg = Math.max(.6, h.seg - h.vit * dt * 6);
        if(h.cible && h.cible.pris) fin.x += Math.sin(t * 15) * 1.2;
        if(h.y < -60 || h.seg <= .6){
          if(h.cible){
            poissons.splice(poissons.indexOf(h.cible), 1);
            setTimeout(function(){ poissons.push(poisson(true)); }, rnd(1500, 4000));
          }
          h.cible = null; h.vit = 0; h.etat = 'attente'; h.minuteur = rnd(7, 13); h.corde = [];
          return;
        }
      }
      // le poisson ferre suit l'hamecon, tete vers le haut, et se debat
      if(h.cible && h.cible.pris){
        var p = h.cible, vif = h.etat === 'lutte' ? 1 : .55;
        var avant = h.corde[NOEUDS - 2], dir = Math.atan2(fin.y - avant.y, fin.x - avant.x);
        p.a = dir + Math.PI + Math.sin(t * 17) * .5 * vif + Math.sin(t * 5.3) * .2;
        p.a = Math.atan2(Math.sin(p.a), Math.cos(p.a));
        p.a = -Math.PI / 2 + (p.a + Math.PI / 2) * .35;           // surtout tete vers le haut
        p.ph += dt * 26 * vif;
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
      if(h.etat === 'attente' || !h.corde.length) return;
      var n = h.corde;
      // la ligne, lissee entre les noeuds ; au-dessus de l'eau elle repart vers la canne
      ctx.strokeStyle = C.clair ? 'rgba(30,50,60,.6)' : 'rgba(220,235,240,.5)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(n[0].x - h.sens * 90, -80);
      ctx.lineTo(n[0].x, n[0].y);
      for(var i = 1; i < n.length - 1; i++){
        var mx = (n[i].x + n[i + 1].x) / 2, my = (n[i].y + n[i + 1].y) / 2;
        ctx.quadraticCurveTo(n[i].x, n[i].y, mx, my);
      }
      var fin = n[n.length - 1], avant = n[n.length - 2];
      ctx.lineTo(fin.x, fin.y);
      ctx.stroke();
      if(Math.random() < .02 && h.etat !== 'remonte') h.rond.push({x: n[0].x, r: 3, a: .35});

      // plomb, hamecon et ver, orientes dans le sens de la ligne
      var ang = Math.atan2(fin.y - avant.y, fin.x - avant.x) - Math.PI / 2;
      ctx.save();
      ctx.translate(fin.x, fin.y);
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
      // attire par l'appat
      if(f.attire && ham.etat === 'appat'){
        var bx = ham.x, by = ham.y + 18;
        cap = Math.atan2(by - f.y, bx - f.x);
        var d = Math.hypot(bx - f.x, by - f.y);
        vit = clamp(d * .9, 14, f.v * 1.1);
      }
      // fuite pendant qu'un autre se fait prendre
      if(ham.cible && ham.cible.pris && ham.cible !== f){
        var dx = f.x - ham.x, dy = f.y - ham.y, dd = Math.hypot(dx, dy);
        if(dd < 220){ cap = Math.atan2(dy, dx); vit = f.v * 2.6; }
      }
      // rester entre la surface et le fond
      if(f.y < H * .1) cap += .6 * (Math.cos(cap) >= 0 ? 1 : -1);
      if(f.y > H * .82) cap -= .6 * (Math.cos(cap) >= 0 ? 1 : -1);
      f.a += clamp(angleDiff(f.a, cap), -2.2 * dt, 2.2 * dt);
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
        ctx.globalAlpha = (C.clair ? .35 : .45) + a.z * .45;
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
