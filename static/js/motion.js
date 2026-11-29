/* FishGuard : petites animations communes (compteurs, progression du
   Security Check-up). Tout est desactive si le telephone demande moins
   d'animations. Aucun appel reseau. */
(function(){
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Fait "monter" un nombre jusqu'a sa valeur (garde le suffixe, ex. "%").
  function countTo(el, to, suffix){
    if(reduce){ el.textContent = to + suffix; return; }
    var from = Number(el.dataset.fgFrom || 0), t0 = performance.now(), dur = 900;
    el.dataset.fgBusy = '1';
    (function step(t){
      var p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.textContent = Math.round(from + (to - from) * e) + suffix;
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
})();
