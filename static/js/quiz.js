/* FishGuard · mini-quiz après un verdict « arnaque »
   Utilisé sous les résultats d'analyse (message, lien, QR code) :
     FGQuiz.attach(conteneur, data.quiz)
   data.quiz vient de /api/analyze (avec quiz:true) ; les bonnes réponses
   restent côté serveur, chaque réponse est corrigée par /api/quiz/reponse. */
(function(){
  const LETTRES = ['A', 'B', 'C', 'D'];
  const ICONE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 0 1 5 .9c0 1.7-2.5 2.2-2.5 3.9"/><circle cx="12" cy="17.2" r=".6" fill="currentColor"/></svg>';

  function el(tag, cls, text){
    const n = document.createElement(tag);
    if(cls) n.className = cls;
    if(text != null) n.textContent = text;
    return n;
  }

  function bilan(bonnes, total){
    if(bonnes === total) return ['Sans faute', 'Tu sauras repérer seul la prochaine arnaque de ce genre.'];
    if(bonnes === 0) return ['À revoir', 'Relis les explications : ce sont les signes qui reviennent dans la plupart des arnaques.'];
    return ['Bien joué', 'Garde en tête les explications des questions manquées : elles te serviront.'];
  }

  function attach(container, quiz){
    container.replaceChildren();
    if(!quiz || !quiz.questions || !quiz.questions.length) return;
    const total = quiz.questions.length;
    let i = 0, bonnes = 0;

    const box = el('section', 'fg-quiz');
    box.setAttribute('aria-label', 'Mini-quiz');
    const head = el('div', 'fg-quiz-head');
    const ic = el('span', 'fg-quiz-ic'); ic.innerHTML = ICONE;
    const titres = el('div', 'fg-quiz-titres');
    titres.appendChild(el('p', 'fg-quiz-eyebrow', 'Mini-quiz · ' + total + ' questions'));
    titres.appendChild(el('h4', 'fg-quiz-title', 'Saurais-tu la repérer seul la prochaine fois ?'));
    head.append(ic, titres);
    const start = el('button', 'fg-quiz-start', 'Commencer');
    start.type = 'button';
    head.appendChild(start);
    box.appendChild(head);

    const dots = el('div', 'fg-quiz-dots');
    for(let k = 0; k < total; k++) dots.appendChild(el('i'));
    const stage = el('div', 'fg-quiz-stage');
    stage.setAttribute('aria-live', 'polite');
    box.append(dots, stage);
    container.appendChild(box);

    function poser(){
      const q = quiz.questions[i];
      stage.replaceChildren();
      const card = el('div', 'fg-quiz-q');
      card.appendChild(el('p', 'fg-quiz-num', 'Question ' + (i + 1) + ' sur ' + total));
      card.appendChild(el('p', 'fg-quiz-enonce', q.q));
      const opts = el('div', 'fg-quiz-opts');
      opts.setAttribute('role', 'group');
      q.options.forEach((txt, j) => {
        const b = el('button', 'fg-quiz-opt');
        b.type = 'button';
        b.appendChild(el('span', 'fg-quiz-lettre', LETTRES[j]));
        b.appendChild(el('span', 'fg-quiz-txt', txt));
        b.addEventListener('click', () => repondre(j, opts, card));
        opts.appendChild(b);
      });
      card.appendChild(opts);
      stage.appendChild(card);
      dots.children[i].className = 'cur';
    }

    async function repondre(choix, opts, card){
      const boutons = Array.from(opts.children);
      boutons.forEach(b => b.disabled = true);
      boutons[choix].classList.add('choisi');
      let rep;
      try{
        const res = await fetch('/api/quiz/reponse', {
          method:'POST', headers:{'Content-Type':'application/json'},
          body: JSON.stringify({jeton: quiz.jeton, question: i, choix})
        });
        if(!res.ok) throw new Error(res.status);
        rep = await res.json();
      } catch(e){
        boutons.forEach(b => b.disabled = false);
        boutons[choix].classList.remove('choisi');
        const err = card.querySelector('.fg-quiz-err') || card.appendChild(el('p', 'fg-quiz-err'));
        err.textContent = 'Réponse non envoyée. Réessaie dans un instant.';
        return;
      }
      const err = card.querySelector('.fg-quiz-err'); if(err) err.remove();
      boutons[rep.bonne].classList.add('bonne');
      if(!rep.correcte) boutons[choix].classList.add('fausse');
      if(rep.correcte) bonnes++;
      dots.children[i].className = rep.correcte ? 'ok' : 'ko';

      const fb = el('div', 'fg-quiz-fb ' + (rep.correcte ? 'ok' : 'ko'));
      fb.appendChild(el('strong', null, rep.correcte ? 'Bonne réponse.' : 'Pas tout à fait.'));
      fb.appendChild(el('span', null, ' ' + rep.explication));
      card.appendChild(fb);

      const suite = el('button', 'fg-quiz-next', i + 1 < total ? 'Question suivante' : 'Voir mon résultat');
      suite.type = 'button';
      suite.addEventListener('click', () => { i++; i < total ? poser() : finir(); });
      card.appendChild(suite);
      suite.focus({preventScroll:true});
    }

    function finir(){
      const [titre, texte] = bilan(bonnes, total);
      stage.replaceChildren();
      const fin = el('div', 'fg-quiz-fin');
      const n = el('div', 'fg-quiz-score');
      n.appendChild(el('b', null, String(bonnes)));
      n.appendChild(el('span', null, ' / ' + total));
      const t = el('div');
      t.appendChild(el('p', 'fg-quiz-fin-titre', titre));
      t.appendChild(el('p', 'fg-quiz-fin-texte', texte));
      fin.append(n, t);
      stage.appendChild(fin);
      box.classList.add('done');
      // Score de vigilance mis a jour (voir vigilance.py)
      fetch('/api/vigilance').then(r => r.ok ? r.json() : null).then(v => {
        if(!v) return;
        const p = el('p', 'fg-quiz-points');
        p.append('Ton score de vigilance : ', el('b', null, v.points + ' points'), ' · ' + v.niveau.nom + '. ');
        const a = el('a', null, 'Voir mon score'); a.href = '/';
        p.appendChild(a);
        stage.appendChild(p);
      }).catch(() => {});
    }

    start.addEventListener('click', () => {
      box.classList.add('open');
      start.remove();
      poser();
    });
  }

  window.FGQuiz = {attach};
})();
