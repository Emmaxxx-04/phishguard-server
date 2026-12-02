/* Fond anime FishGuard : petits poissons qui nagent, attrapes au hasard par un
   hamecon. Extrait du tableau de bord pour etre reutilise (page d'accueil). */
(function(){
  if(!document.getElementById("oceanBg")) return;
  const canvas = document.getElementById('oceanBg');
  const ctx = canvas.getContext('2d');
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  let W, H, DPR;
  function resize(){
    DPR = Math.min(window.devicePixelRatio || 1, 2);
    W = canvas.width = window.innerWidth * DPR;
    H = canvas.height = window.innerHeight * DPR;
    canvas.style.width = window.innerWidth + 'px';
    canvas.style.height = window.innerHeight + 'px';
    ctx.setTransform(DPR,0,0,DPR,0,0);
  }
  window.addEventListener('resize', resize);
  resize();

  function isLight(){ return document.documentElement.getAttribute('data-theme') === 'light'; }
  function fishColors(){
    if(window.fgTheme && fgTheme.poissons) return fgTheme.poissons();
    return isLight()
      ? ['#5B2E7A', '#127A63', '#6B2E8C', '#1E8A6A']   // plus saturé/sombre pour rester lisible sur fond clair
      : ['#4FE0C2', '#7FE9D4', '#E3C9F2', '#C9A0E0'];
  }
  function hookColor(){ if(window.fgTheme && fgTheme.hamecon) return fgTheme.hamecon(); return isLight() ? '#B5650D' : '#FFC53D'; }

  const FISH_COUNT = window.innerWidth < 720 ? 5 : 9;

  function makeFish(){
    const dir = Math.random() < 0.5 ? 1 : -1;
    const colors = fishColors();
    return {
      x: Math.random() * window.innerWidth,
      y: 60 + Math.random() * (window.innerHeight - 160),
      size: 11 + Math.random() * 10,
      speed: (0.18 + Math.random() * 0.28) * dir,
      dir,
      color: colors[Math.floor(Math.random()*colors.length)],
      wob: Math.random() * Math.PI * 2,
      opacity: (isLight() ? 0.14 : 0.20) + Math.random() * 0.12,
      caught: false,
    };
  }

  let fish = Array.from({length: FISH_COUNT}, makeFish);

  // Recolore l'ensemble des poissons existants quand le theme change,
  // sans interrompre l'animation en cours.
  window.addEventListener('fishguard-theme-changed', () => {
    const colors = fishColors();
    fish.forEach(f => { f.color = colors[Math.floor(Math.random()*colors.length)]; });
  });

  // Hameçon : descend lentement, "attrape" un poisson proche, puis remonte.
  let hook = null;
  function spawnHook(){
    const target = fish[Math.floor(Math.random()*fish.length)];
    if(!target || target.caught) return;
    hook = {
      x: target.x,
      y: -40,
      state: 'down', // down -> catch -> up
      targetY: target.y,
      target,
      t: 0,
    };
  }

  function drawFish(f){
    ctx.save();
    ctx.translate(f.x, f.y + Math.sin(f.wob) * 4);
    ctx.scale(f.dir, 1);
    ctx.globalAlpha = f.opacity;
    ctx.fillStyle = f.color;
    // corps
    ctx.beginPath();
    ctx.ellipse(0, 0, f.size, f.size * 0.52, 0, 0, Math.PI * 2);
    ctx.fill();
    // queue
    ctx.beginPath();
    ctx.moveTo(-f.size * 0.9, 0);
    ctx.lineTo(-f.size * 1.5, -f.size * 0.5);
    ctx.lineTo(-f.size * 1.5, f.size * 0.5);
    ctx.closePath();
    ctx.fill();
    // nageoire dorsale (rappel du logo)
    ctx.beginPath();
    ctx.moveTo(-f.size * 0.05, -f.size * 0.45);
    ctx.lineTo(f.size * 0.15, -f.size * 0.95);
    ctx.lineTo(f.size * 0.35, -f.size * 0.4);
    ctx.closePath();
    ctx.fill();
    // oeil
    ctx.globalAlpha = f.opacity * 1.6;
    ctx.beginPath();
    ctx.arc(f.size * 0.45, -f.size * 0.08, f.size * 0.09, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function drawSplash(x, y, t){
    const r = 4 + t * 1.8;
    ctx.save();
    ctx.globalAlpha = Math.max(0, (isLight() ? 0.32 : 0.28) - t * 0.02);
    ctx.strokeStyle = hookColor();
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(x, y, r, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  function drawHook(h){
    ctx.save();
    // ligne de peche : un peu plus marquée pour qu'on suive bien sa trajectoire
    ctx.globalAlpha = isLight() ? 0.42 : 0.38;
    ctx.strokeStyle = hookColor();
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(h.x, 0);
    ctx.lineTo(h.x, h.y);
    ctx.stroke();
    // hameçon : visible mais mesuré
    ctx.globalAlpha = isLight() ? 0.45 : 0.5;
    ctx.lineWidth = 2.1;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.arc(h.x, h.y + 6, 6, 0.3, Math.PI * 1.35);
    ctx.stroke();
    // pointe (petit trait pour lire clairement la forme d'hameçon)
    ctx.beginPath();
    ctx.moveTo(h.x - 5.5, h.y + 3.5);
    ctx.lineTo(h.x - 6.5, h.y - 0.5);
    ctx.stroke();
    ctx.restore();
  }

  // Poisson accroché : suit desormais l'hamecon pendant qu'il remonte,
  // au lieu de disparaitre instantanement. Se debat un peu (wiggle) et
  // bascule progressivement à la verticale pour donner l'impression
  // d'etre tiré hors de l'eau.
  function drawCaughtFish(f, h){
    const wiggle = Math.sin(h.t * 0.45) * (h.state === 'up' ? 5 : 9);
    const tilt = h.state === 'up' ? Math.PI / 2.3 : Math.PI / 8;
    ctx.save();
    ctx.translate(h.x + wiggle, h.y + 9);
    ctx.rotate(tilt * f.dir);
    ctx.scale(f.dir, 1);
    ctx.globalAlpha = Math.min(f.opacity * 1.6, 0.55);
    ctx.fillStyle = f.color;
    ctx.beginPath();
    ctx.ellipse(0, 0, f.size, f.size * 0.52, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(-f.size * 0.9, 0);
    ctx.lineTo(-f.size * 1.5, -f.size * 0.5);
    ctx.lineTo(-f.size * 1.5, f.size * 0.5);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  let lastHookAttempt = 0;

  function tick(ts){
    ctx.clearRect(0, 0, window.innerWidth, window.innerHeight);

    fish.forEach(f => {
      if(f.caught) return;
      f.x += f.speed;
      f.wob += 0.02;
      if(f.x < -30) f.x = window.innerWidth + 30;
      if(f.x > window.innerWidth + 30) f.x = -30;
      drawFish(f);
    });

    if(hook){
      if(hook.state === 'down'){
        hook.y += 1.8;
        if(hook.y >= hook.targetY){
          hook.state = 'catch';
          hook.target.caught = true;
          hook.t = 0;
        }
      } else if(hook.state === 'catch'){
        hook.t += 1;
        drawSplash(hook.x, hook.y, hook.t);
        if(hook.t > 18){ hook.state = 'up'; }
      } else if(hook.state === 'up'){
        hook.y -= 2.4;
        hook.t += 1;
        if(hook.y <= -40){
          const idx = fish.indexOf(hook.target);
          if(idx !== -1) fish[idx] = makeFish();
          hook = null;
        }
      }
      if(hook){
        if(hook.state === 'catch' || hook.state === 'up'){
          drawCaughtFish(hook.target, hook);
        }
        drawHook(hook);
      }
    }

    if(!prefersReducedMotion){
      if(!hook && ts - lastHookAttempt > 4000 + Math.random()*3500){
        lastHookAttempt = ts;
        spawnHook();
      }
      requestAnimationFrame(tick);
    }
  }

  if(!prefersReducedMotion){
    requestAnimationFrame(tick);
  } else {
    // Etat statique respectueux de prefers-reduced-motion : un seul rendu, pas de boucle.
    fish.forEach(drawFish);
  }
})();
