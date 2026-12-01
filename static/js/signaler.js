/* FishGuard · bouton « Signaler à la communauté »
   Utilise sous les resultats d'analyse (message, lien, QR code) :
     FGSignaler.attach(conteneur, () => ({type: 'lien', valeur: url}))
   Le signalement passe par /api/signalements (compte requis). */
(function(){
  const CATEGORIES = [
    ['mobile_money', 'Mobile Money'],
    ['faux_transfert', 'Faux transfert'],
    ['fausse_admin', 'Fausse administration'],
    ['faux_gain', 'Faux gain / sondage'],
    ['emploi', 'Fausse offre d’emploi'],
    ['faux_site', 'Faux site'],
    ['autre', 'Autre'],
  ];
  const TYPE_LABEL = {lien: 'Lien', numero: 'Numéro', message: 'Message'};
  const FLAG = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 22V4"/><path d="M4 4h12l-2 4 2 4H4"/></svg>';

  function el(tag, cls, text){
    const n = document.createElement(tag);
    if(cls) n.className = cls;
    if(text != null) n.textContent = text;
    return n;
  }

  function progress(fiche){
    const row = el('div', 'fg-rep-fiche' + (fiche.statut === 'confirme' ? ' ok' : ''));
    const head = el('div', 'fg-rep-fiche-head');
    head.appendChild(el('span', 'fg-rep-kind', TYPE_LABEL[fiche.type] || fiche.type));
    head.appendChild(el('span', 'fg-rep-value', fiche.affichage));
    row.appendChild(head);
    const dots = el('div', 'fg-rep-dots');
    const n = Math.min(fiche.signalements, fiche.seuil);
    for(let i = 0; i < fiche.seuil; i++){
      const d = el('i', i < n ? 'on' : '');
      d.style.animationDelay = (0.15 + i * 0.12) + 's';
      dots.appendChild(d);
    }
    row.appendChild(dots);
    let txt;
    if(fiche.statut === 'confirme') txt = 'Confirmé : FishGuard alerte désormais tous les utilisateurs.';
    else txt = fiche.signalements + ' / ' + fiche.seuil + ' signalements. Confirmé dès ' + fiche.seuil + ' personnes différentes.';
    if(fiche.deja_signale) txt = 'Tu l’avais déjà signalé. ' + txt;
    row.appendChild(el('p', 'fg-rep-note', txt));
    return row;
  }

  function attach(container, getPayload, opts){
    opts = opts || {};
    container.replaceChildren();
    const box = el('div', 'fg-report');
    const btn = el('button', 'fg-report-btn');
    btn.type = 'button';
    btn.innerHTML = FLAG;
    btn.appendChild(el('span', null, opts.label || 'Signaler à la communauté'));
    const hint = el('span', 'fg-report-hint', opts.hint || 'Ton signalement aide à protéger les autres.');
    const top = el('div', 'fg-report-top');
    top.append(btn, hint);

    const panel = el('div', 'fg-report-panel');
    panel.appendChild(el('p', 'fg-report-q', 'De quel type d’arnaque s’agit-il ?'));
    const chips = el('div', 'fg-report-chips');
    let chosen = null;
    CATEGORIES.forEach(([key, label]) => {
      const c = el('button', 'fg-chip', label);
      c.type = 'button';
      c.addEventListener('click', () => {
        chosen = chosen === key ? null : key;
        chips.querySelectorAll('.fg-chip').forEach(x => x.classList.toggle('on', x === c && chosen === key));
      });
      chips.appendChild(c);
    });
    panel.appendChild(chips);
    const actions = el('div', 'fg-report-actions');
    const send = el('button', 'fg-report-send', 'Envoyer le signalement');
    send.type = 'button';
    const cancel = el('button', 'fg-report-cancel', 'Annuler');
    cancel.type = 'button';
    actions.append(send, cancel);
    panel.appendChild(actions);
    panel.appendChild(el('p', 'fg-report-privacy',
      'Seuls le lien, le numéro ou une empreinte du message sont conservés, jamais le message complet. Ton nom n’apparaît nulle part.'));
    const out = el('div', 'fg-report-out');
    box.append(top, panel, out);
    container.appendChild(box);

    btn.addEventListener('click', () => {
      box.classList.toggle('open');
      if(box.classList.contains('open')) panel.querySelector('.fg-chip').focus({preventScroll:true});
    });
    cancel.addEventListener('click', () => box.classList.remove('open'));
    send.addEventListener('click', async () => {
      const payload = Object.assign({}, getPayload(), {categorie: chosen, source: 'web'});
      send.disabled = true;
      out.replaceChildren(el('p', 'fg-report-wait', 'Envoi…'));
      try{
        const res = await fetch('/api/signalements', {
          method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
        });
        const data = await res.json().catch(() => ({}));
        out.replaceChildren();
        if(res.status === 401){
          const p = el('p', 'fg-report-err', 'Connecte-toi pour signaler une arnaque. ');
          const a = el('a', null, 'Se connecter →');
          a.href = '/login?next=' + encodeURIComponent(location.pathname);
          p.appendChild(a);
          out.appendChild(p);
          return;
        }
        if(!res.ok){
          out.appendChild(el('p', 'fg-report-err', res.status === 429
            ? 'Beaucoup de signalements d’un coup. Réessaie dans un moment.'
            : (data.error ? data.error.charAt(0).toUpperCase() + data.error.slice(1) + '.' : 'Signalement non enregistré.')));
          return;
        }
        box.classList.remove('open');
        box.classList.add('done');
        btn.disabled = true;
        btn.lastChild.textContent = 'Signalé, merci !';
        hint.textContent = 'Voir la liste noire →';
        hint.classList.add('link');
        hint.onclick = () => { location.href = '/signaler'; };
        const list = el('div', 'fg-rep-list');
        (data.fiches || []).forEach(f => list.appendChild(progress(f)));
        out.appendChild(list);
        if(opts.onDone) opts.onDone(data);
      } catch(e){
        out.replaceChildren(el('p', 'fg-report-err', 'Impossible d’envoyer le signalement pour le moment.'));
      } finally {
        send.disabled = false;
      }
    });
    return box;
  }

  window.FGSignaler = {attach, progress};
})();
